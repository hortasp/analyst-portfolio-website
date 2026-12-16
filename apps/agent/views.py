from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST
from django_ratelimit.decorators import ratelimit

from apps.core.sections import require_section
from apps.core.views import client_ip_hash

from .models import AgentConfig, Conversation
from .service import run_agent

SESSION_KEY = "agent_conversation"


def agent_rate(group, request):
    return AgentConfig.load().rate_limit or "20/h"


def _conversation(request, create=False):
    conversation = None
    conversation_id = request.session.get(SESSION_KEY)
    if conversation_id:
        conversation = Conversation.objects.filter(pk=conversation_id).first()
    if conversation is None and create:
        conversation = Conversation.objects.create(
            language=translation.get_language() or "", ip_hash=client_ip_hash(request)
        )
        request.session[SESSION_KEY] = str(conversation.pk)
    return conversation


def session_messages(request):
    conversation = _conversation(request)
    if not conversation:
        return []
    return list(conversation.messages.prefetch_related("tool_calls"))


def agent_page(request):
    section = require_section("agent")
    config = AgentConfig.load()
    return render(
        request,
        "agent/agent.html",
        {
            "section": section,
            "agent_config": config,
            "chat_messages": session_messages(request),
        },
    )


@require_GET
def history(request):
    """Hydrate the floating assistant with the current session conversation."""
    require_section("agent")
    messages = session_messages(request)
    return render(
        request,
        "agent/_messages.html",
        {
            "chat_messages": messages,
            "empty_status": ""
            if messages
            else _(
                "Ask a question about the CV, stories, studies, open data, or how this site works."
            ),
        },
    )


@require_POST
@ratelimit(key="ip", rate=agent_rate, method="POST", block=False)
def ask(request):
    require_section("agent")
    question = request.POST.get("question", "").strip()[:1000]
    if not question:
        return render(request, "agent/_error.html", {"error": "empty"})
    if getattr(request, "limited", False):
        return render(request, "agent/_error.html", {"error": "limited"})
    conversation = _conversation(request, create=True)
    answer = run_agent(conversation, question, translation.get_language() or "en")
    # Ensure tool chips can render without an extra query in the template.
    list(answer.tool_calls.all())
    return render(request, "agent/_exchange.html", {"question": question, "answer": answer})


@require_POST
def reset(request):
    request.session.pop(SESSION_KEY, None)
    return redirect("agent")
