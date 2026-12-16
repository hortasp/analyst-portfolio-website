import re

from django import template
from django.template.loader import render_to_string
from django.urls import translate_url as django_translate_url
from django.utils.safestring import mark_safe

from apps.core.artifacts import render_markdown, render_markdown_with_artifacts

register = template.Library()

# Inline artwork. Use {% icon "mark" %} or {% icon "ornament" "hero__ornament" %}.
GRAPHICS = {
    "mark": "partials/graphics/mark.html",
    "ornament": "partials/graphics/ornament.html",
    "empty": "partials/graphics/empty.html",
    "search": "partials/graphics/search.html",
    "menu": "partials/graphics/menu.html",
    "theme": "partials/graphics/theme.html",
}
_CLASS_NAME = re.compile(r"[^A-Za-z0-9_\- ]+")


@register.simple_tag
def icon(name, css_class=""):
    """Inline one of the shared graphics (mark, ornament, empty, search, menu, theme)."""
    template_name = GRAPHICS.get(name)
    if template_name is None:
        return ""
    extra = _CLASS_NAME.sub("", css_class or "").strip()
    classes = f"graphic {extra}".strip()
    return mark_safe(render_to_string(template_name, {"css_class": classes}))  # noqa: S308


@register.simple_tag
def translate_url(path, language):
    """Return the same path in another language (for hreflang and language switcher)."""
    return django_translate_url(path, language)


@register.filter(name="markdown")
def markdown_filter(text):
    return mark_safe(render_markdown(text or ""))  # noqa: S308


@register.filter(name="artifacts")
def artifacts_filter(text):
    return render_markdown_with_artifacts(text or "", trusted=True)


@register.filter
def tr(obj, field):
    """{{ obj|tr:"title" }} → translated value with fallback to any language."""
    if obj is None:
        return ""
    value = obj.safe_translation_getter(field, any_language=True)
    return value or ""


@register.filter
def highlight(snippet):
    """Turn FTS snippet markers into <mark> after escaping."""
    from django.utils.html import escape

    return mark_safe(escape(snippet or "").replace("[[", "<mark>").replace("]]", "</mark>"))  # noqa: S308


@register.simple_tag(takes_context=True)
def section_label(context, key, default=""):
    for section in context.get("nav_sections_all", []) or []:
        if section.key == key:
            return section.display_label
    from apps.core.models import NavSection

    section = NavSection.objects.filter(key=key).first()
    return section.display_label if section else default
