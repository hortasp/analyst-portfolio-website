"""Artifact blocks: the shared format for study bodies and agent answers.

A document is a list of blocks: text, resources, chart or table. In Markdown, non-text blocks
are written as fenced code blocks (```chart, ```table, ```resources) containing JSON.
"""

import json
import re
from typing import Annotated, Literal
from urllib.parse import urlparse

import markdown as md
import nh3
from django.template.loader import render_to_string
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _
from pydantic import (
    BaseModel,
    Field,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)

# --- Markdown -------------------------------------------------------------------------------

ALLOWED_TAGS = {
    "a",
    "abbr",
    "b",
    "blockquote",
    "br",
    "code",
    "dd",
    "del",
    "details",
    "div",
    "dl",
    "dt",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "img",
    "li",
    "ol",
    "p",
    "pre",
    "s",
    "span",
    "strong",
    "sub",
    "summary",
    "sup",
    "table",
    "tbody",
    "td",
    "th",
    "thead",
    "tr",
    "ul",
}
ALLOWED_ATTRIBUTES = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title", "width", "height"},
    "th": {"align"},
    "td": {"align"},
    "code": {"class"},
    "span": {"class"},
    "div": {"class"},
}


def render_markdown(text: str) -> str:
    html = md.markdown(text or "", extensions=["extra", "sane_lists"], output_format="html")
    return nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer",
    )


# --- Block schemas --------------------------------------------------------------------------


class TextBlock(BaseModel):
    type: Literal["text"]
    markdown: str = Field(max_length=30_000)


class ResourceItem(BaseModel):
    kind: str = Field(max_length=30)
    slug: str | None = Field(default=None, max_length=200)
    url: str | None = Field(default=None, max_length=1000)
    title: str | None = Field(default=None, max_length=300)


class ResourcesBlock(BaseModel):
    type: Literal["resources"]
    title: str | None = Field(default=None, max_length=200)
    items: list[ResourceItem] = Field(max_length=30)


class Series(BaseModel):
    name: str = Field(default="", max_length=200)
    data: list[float | None] = Field(max_length=2000)


class ChartBlock(BaseModel):
    type: Literal["chart"]
    chart_type: Literal["bar", "line", "pie", "doughnut"] = "bar"
    title: str = Field(default="", max_length=300)
    x: list[str] = Field(max_length=2000)
    series: list[Series] = Field(min_length=1, max_length=12)
    y_label: str = Field(default="", max_length=120)
    source: str = Field(default="", max_length=500)
    stacked: bool = False
    horizontal: bool = False

    @field_validator("x", mode="before")
    @classmethod
    def labels_as_text(cls, value):
        return [str(v) for v in value] if isinstance(value, list) else value

    @model_validator(mode="after")
    def lengths_match(self):
        for serie in self.series:
            if len(serie.data) != len(self.x):
                raise ValueError(
                    f"series '{serie.name}' has {len(serie.data)} values for {len(self.x)} labels"
                )
        return self


class TableBlock(BaseModel):
    type: Literal["table"]
    columns: list[str] = Field(min_length=1, max_length=30)
    rows: list[list[str | float | int | None]] = Field(max_length=500)
    caption: str = Field(default="", max_length=300)


Block = Annotated[TextBlock | ResourcesBlock | ChartBlock | TableBlock, Field(discriminator="type")]
BLOCK_ADAPTER = TypeAdapter(Block)


class InvalidBlock(BaseModel):
    type: Literal["invalid"] = "invalid"
    source_type: str = ""
    error: str = ""


def validate_blocks(raw_blocks) -> list:
    blocks = []
    for raw in raw_blocks if isinstance(raw_blocks, list) else []:
        try:
            blocks.append(BLOCK_ADAPTER.validate_python(raw))
        except ValidationError as exc:
            kind = raw.get("type", "") if isinstance(raw, dict) else ""
            first = exc.errors()[0] if exc.errors() else {}
            blocks.append(InvalidBlock(source_type=str(kind), error=str(first.get("msg", exc))))
    return blocks


# --- Markdown with fenced blocks ------------------------------------------------------------

FENCE = re.compile(
    r"^(```|~~~)(chart|table|resources)[ \t]*\n(.*?)\n\1[ \t]*$", re.DOTALL | re.MULTILINE
)


def parse_markdown_blocks(text: str) -> list[dict]:
    """Split Markdown into raw block dicts (not yet validated)."""
    raw, position = [], 0
    text = (text or "").replace("\r\n", "\n")
    for match in FENCE.finditer(text):
        before = text[position : match.start()]
        if before.strip():
            raw.append({"type": "text", "markdown": before})
        position = match.end()
        kind, payload = match.group(2), match.group(3)
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:
            raw.append({"type": kind, "__error": f"invalid JSON: {exc.msg} (line {exc.lineno})"})
            continue
        if kind == "resources":
            data = {"items": data} if isinstance(data, list) else dict(data)
        elif not isinstance(data, dict):
            raw.append({"type": kind, "__error": "expected a JSON object"})
            continue
        else:
            data = dict(data)
            if kind == "chart" and "type" in data and "chart_type" not in data:
                data["chart_type"] = data.pop("type")
        data["type"] = kind
        raw.append(data)
    rest = text[position:]
    if rest.strip():
        raw.append({"type": "text", "markdown": rest})
    return raw


def blocks_from_markdown(text: str) -> list:
    blocks = []
    for raw in parse_markdown_blocks(text):
        if "__error" in raw:
            blocks.append(InvalidBlock(source_type=raw["type"], error=raw["__error"]))
        else:
            blocks.extend(validate_blocks([raw]))
    return blocks


# --- Rendering ------------------------------------------------------------------------------


def _safe_external(url: str | None) -> bool:
    if not url:
        return False
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _normalize(url: str) -> str:
    return url.strip().rstrip("/")


def resolve_resources(block: ResourcesBlock, trusted: bool, allowed_urls=None) -> list[dict]:
    from apps.search.registry import KINDS, get_public_object

    allowed = {_normalize(u) for u in (allowed_urls or [])}
    items, seen = [], set()
    for item in block.items:
        if item.kind == "external":
            if not _safe_external(item.url):
                continue
            if not trusted and _normalize(item.url) not in allowed:
                continue
            key = ("external", item.url)
            entry = {
                "title": item.title or urlparse(item.url).netloc,
                "url": item.url,
                "kind_label": _("Source"),
                "summary": urlparse(item.url).netloc,
                "external": True,
            }
        else:
            obj = get_public_object(item.kind, item.slug or "")
            if obj is None:
                continue
            key = (item.kind, obj.pk)
            doc = obj.search_document()
            entry = {
                "title": doc["title"],
                "url": obj.get_absolute_url(),
                "kind": item.kind,
                "kind_label": KINDS[item.kind].label,
                "summary": (doc.get("summary") or "")[:220],
                "external": False,
            }
        if key not in seen:
            seen.add(key)
            items.append(entry)
    return items


def chart_config(block: ChartBlock) -> dict:
    circular = block.chart_type in {"pie", "doughnut"}
    config = {
        "type": block.chart_type,
        "data": {
            "labels": block.x,
            "datasets": [{"label": s.name, "data": s.data} for s in block.series],
        },
        "options": {
            "responsive": True,
            "maintainAspectRatio": False,
            "plugins": {
                "title": {"display": bool(block.title), "text": block.title},
                "legend": {"display": circular or len(block.series) > 1},
            },
        },
    }
    if not circular:
        config["options"]["scales"] = {
            "x": {"stacked": block.stacked},
            "y": {
                "stacked": block.stacked,
                "beginAtZero": block.chart_type == "bar",
                "title": {"display": bool(block.y_label), "text": block.y_label},
            },
        }
        if block.horizontal and block.chart_type == "bar":
            config["options"]["indexAxis"] = "y"
    return config


def render_blocks(blocks, trusted: bool = False, allowed_urls=None) -> str:
    parts = []
    for index, block in enumerate(blocks):
        if isinstance(block, TextBlock):
            parts.append(
                format_html(
                    '<div class="artifact artifact-text prose">{}</div>',
                    mark_safe(render_markdown(block.markdown)),
                )
            )  # noqa: S308
        elif isinstance(block, ResourcesBlock):
            items = resolve_resources(block, trusted, allowed_urls)
            if items:
                parts.append(
                    render_to_string("artifacts/resources.html", {"block": block, "items": items})
                )
        elif isinstance(block, ChartBlock):
            parts.append(
                render_to_string(
                    "artifacts/chart.html",
                    {
                        "block": block,
                        "config": chart_config(block),
                        "chart_id": f"chart-{id(block)}-{index}",
                    },
                )
            )
        elif isinstance(block, TableBlock):
            parts.append(render_to_string("artifacts/table.html", {"block": block}))
        elif isinstance(block, InvalidBlock) and trusted:
            parts.append(render_to_string("artifacts/error.html", {"block": block}))
    return mark_safe("\n".join(parts))  # noqa: S308


def render_markdown_with_artifacts(text: str, trusted: bool = True) -> str:
    return render_blocks(blocks_from_markdown(text), trusted=trusted)


def plain_text(text: str) -> str:
    """Markdown body without fenced artifact payloads, for search and the agent."""
    return FENCE.sub("", text or "")
