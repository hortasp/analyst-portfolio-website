from django import template
from django.utils.translation import gettext as _

from apps.core.artifacts import render_blocks, validate_blocks

register = template.Library()

TOOL_LABELS = {
    "search_content": _("Search portfolio"),
    "list_tags": _("List tags"),
    "get_item": _("Read item"),
    "get_section": _("Read section"),
    "list_capabilities": _("List capabilities"),
    "list_data_sources": _("List data sources"),
    "list_tools": _("List tools"),
    "get_project_docs": _("Project docs"),
    "read_project_file": _("Read project file"),
    "search_project_docs": _("Search project docs"),
}


@register.filter
def render_answer(message):
    """Blocks were validated and external links filtered when the answer was saved."""
    return render_blocks(validate_blocks(message.blocks or []), trusted=True)


@register.filter
def tool_label(name: str) -> str:
    if name in TOOL_LABELS:
        return str(TOOL_LABELS[name])
    if name.startswith("cis_") or "_cis_" in name:
        return "CIS"
    if name.startswith("ine_") or "_ine_" in name:
        return "INE"
    if "datosgob" in name or "datos_gob" in name:
        return "datos.gob.es"
    if name.endswith("_mcp") or "mcp" in name:
        return _("MCP tool")
    friendly = name.replace("_", " ").strip()
    return friendly[:1].upper() + friendly[1:] if friendly else name
