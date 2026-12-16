import json
import logging
import re
import time

from django.conf import settings
from django.utils import translation
from django.utils.translation import gettext as _

from apps.core.artifacts import InvalidBlock, ResourcesBlock, TextBlock, validate_blocks
from apps.core.models import NavSection, SiteSettings
from apps.search.registry import visible_kinds

from .connectors import enabled_source_summary
from .llm import AgentUnavailable, budget_exhausted, get_client, record_usage
from .models import AgentConfig, Message, ToolCallLog
from .tools import build_tools, to_json

logger = logging.getLogger(__name__)

PLACEHOLDER = re.compile(
    r"\{(owner_name|persona|sections|language|data_sources|"
    r"routing_instructions|kinds)\}"
)
URL = re.compile(r"https?://[^\s\"'<>\\]+")


def render_system_prompt(config: AgentConfig, language: str) -> str:
    site = SiteSettings.load()
    sections = ", ".join(
        s.display_label
        for s in NavSection.objects.filter(visible=True)
        if s.key not in {"agent", "contact"}
    )
    values = {
        "owner_name": site.owner_name,
        "persona": config.t("persona"),
        "sections": sections,
        "language": dict(settings.LANGUAGES).get(language, language),
        "data_sources": enabled_source_summary(),
        "routing_instructions": config.routing_instructions,
        "kinds": ", ".join(visible_kinds()),
    }
    return PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), config.system_prompt_template)


def parse_blocks(content: str) -> list | None:
    """Extract and validate {"blocks": [...]} from a model reply; None if unusable."""
    text = (content or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    raw = data.get("blocks") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return None
    blocks = [b for b in validate_blocks(raw) if not isinstance(b, InvalidBlock)]
    return blocks or None


def _filter_external(blocks, allowed_urls: set[str]):
    allowed = {u.rstrip("/.,);") for u in allowed_urls}
    for block in blocks:
        if isinstance(block, ResourcesBlock):
            block.items = [
                i
                for i in block.items
                if i.kind != "external" or (i.url or "").rstrip("/") in allowed
            ]
    return [b for b in blocks if not (isinstance(b, ResourcesBlock) and not b.items)]


def _history(conversation, limit: int, exclude_id: int):
    previous = list(
        conversation.messages.exclude(pk=exclude_id)
        .exclude(text="")
        .order_by("-created", "-id")[:limit]
    )
    return [{"role": m.role, "content": m.text} for m in reversed(previous)]


def _execute(tool, arguments: str, message: Message):
    started = time.monotonic()
    error, result = "", None
    try:
        args = json.loads(arguments or "{}")
        if not isinstance(args, dict):
            raise ValueError("arguments must be a JSON object")
        result = tool.handler(**args)
    except Exception as exc:
        logger.warning("Tool %s failed: %s", tool.name, exc)
        error = f"{type(exc).__name__}: {exc}"
        result = {"error": error}
        args = {"raw": arguments}
    text = to_json(result)
    ToolCallLog.objects.create(
        message=message,
        tool=tool.name,
        arguments=args,
        result_preview=text[:2000],
        duration_ms=int((time.monotonic() - started) * 1000),
        error=error,
    )
    return text


def run_agent(conversation, question: str, language: str, client=None) -> Message:
    config = AgentConfig.load()
    user_message = Message.objects.create(conversation=conversation, role="user", text=question)
    answer = Message.objects.create(conversation=conversation, role="assistant")
    with translation.override(language):
        try:
            blocks = _answer(config, conversation, question, language, answer, user_message, client)
        except AgentUnavailable as exc:
            logger.warning("Agent unavailable: %s", exc)
            answer.error = str(exc)
            blocks = [
                TextBlock(
                    type="text",
                    markdown=_("The assistant is not available right now. Please try again later."),
                )
            ]
        except Exception as exc:
            logger.exception("Agent run failed")
            answer.error = f"{type(exc).__name__}: {exc}"
            blocks = [
                TextBlock(
                    type="text",
                    markdown=_(
                        "Something went wrong while preparing the answer. Please try again."
                    ),
                )
            ]
    answer.blocks = [b.model_dump() for b in blocks]
    answer.text = "\n\n".join(b.markdown for b in blocks if isinstance(b, TextBlock)).strip()
    if not answer.text:
        answer.text = _plaintext_fallback(blocks)
    answer.text = answer.text[:4000]
    answer.save()
    return answer


def _plaintext_fallback(blocks) -> str:
    """Keep a short history-friendly summary when the reply has no text blocks."""
    parts = []
    for block in blocks:
        kind = getattr(block, "type", "") or ""
        if kind == "chart":
            parts.append(getattr(block, "title", None) or _("Chart"))
        elif kind == "resources":
            items = getattr(block, "items", None) or []
            labels = [
                getattr(i, "title", None) or getattr(i, "slug", None) or getattr(i, "url", None)
                for i in items
            ]
            labels = [str(x) for x in labels if x]
            parts.append(", ".join(labels[:6]) if labels else _("Resources"))
        else:
            dump = getattr(block, "model_dump", None)
            if callable(dump):
                parts.append(str(dump())[:120])
    return " · ".join(str(p) for p in parts if p) or _("(assistant reply)")


def _answer(config, conversation, question, language, answer, user_message, client):
    if not config.enabled:
        raise AgentUnavailable("The assistant is disabled in the admin.")
    if budget_exhausted(config):
        return [
            TextBlock(
                type="text",
                markdown=_("The assistant has reached its daily limit. Please come back tomorrow."),
            )
        ]
    client = client or get_client(config)
    tools = build_tools()
    messages = [{"role": "system", "content": render_system_prompt(config, language)}]
    messages += _history(conversation, config.history_messages, user_message.pk)
    messages.append({"role": "user", "content": question})
    allowed_urls: set[str] = set()
    final = ""
    record_usage(0, 0, requests=1)

    for iteration in range(config.max_tool_iterations + 1):
        kwargs = {
            "model": config.model,
            "messages": messages,
            "temperature": config.temperature,
            "max_tokens": config.max_output_tokens,
        }
        if tools and iteration < config.max_tool_iterations:
            kwargs["tools"] = [t.schema() for t in tools.values()]
        response = client.chat.completions.create(**kwargs)
        _count(answer, response)
        reply = response.choices[0].message
        calls = getattr(reply, "tool_calls", None) or []
        if calls and "tools" in kwargs:
            messages.append(
                {
                    "role": "assistant",
                    "content": reply.content or "",
                    "tool_calls": [
                        {
                            "id": c.id,
                            "type": "function",
                            "function": {
                                "name": c.function.name,
                                "arguments": c.function.arguments,
                            },
                        }
                        for c in calls
                    ],
                }
            )
            for call in calls:
                tool = tools.get(call.function.name)
                if tool is None:
                    text = to_json({"error": f"Unknown tool {call.function.name}"})
                else:
                    text = _execute(tool, call.function.arguments, answer)
                    allowed_urls.update(URL.findall(text))
                messages.append({"role": "tool", "tool_call_id": call.id, "content": text})
            continue
        final = reply.content or ""
        break

    blocks = parse_blocks(final)
    if blocks is None and final.strip():
        response = client.chat.completions.create(
            model=config.model,
            temperature=0,
            max_tokens=config.max_output_tokens,
            response_format={"type": "json_object"},
            messages=messages
            + [
                {"role": "assistant", "content": final},
                {
                    "role": "user",
                    "content": "Rewrite your last answer as the required JSON "
                    'object {"blocks": [...]} and nothing else.',
                },
            ],
        )
        _count(answer, response)
        blocks = parse_blocks(response.choices[0].message.content or "")
    if blocks is None:
        blocks = [TextBlock(type="text", markdown=final or _("I could not find an answer."))]
    return _filter_external(blocks, allowed_urls)


def _count(answer, response):
    usage = getattr(response, "usage", None)
    prompt = getattr(usage, "prompt_tokens", 0) or 0
    completion = getattr(usage, "completion_tokens", 0) or 0
    answer.prompt_tokens += prompt
    answer.completion_tokens += completion
    record_usage(prompt, completion)
