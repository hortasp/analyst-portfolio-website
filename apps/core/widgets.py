from django import forms
from django.forms.widgets import TextInput
from unfold.widgets import INPUT_CLASSES, UnfoldAdminTextareaWidget


class MarkdownWidget(UnfoldAdminTextareaWidget):
    template_name = "admin/widgets/markdown.html"

    class Media:
        js = ("vendor/chart.umd.js", "js/artifacts.js", "admin/js/markdown-widget.js")
        css = {"all": ("admin/css/markdown-widget.css",)}

    def __init__(self, attrs=None):
        attrs = {"rows": 14, "data-markdown": "1", **(attrs or {})}
        super().__init__(attrs)


class ColorPickerWidget(TextInput):
    """Native colour picker swatch + hex text input (works on mobile and desktop)."""

    template_name = "admin/widgets/color_picker.html"

    class Media:
        css = {"all": ("admin/css/color-picker.css",)}
        js = ("admin/js/color-picker.js",)

    def __init__(self, attrs=None):
        extra = {
            "spellcheck": "false",
            "autocomplete": "off",
            "pattern": "#[0-9A-Fa-f]{6}",
            "placeholder": "#2457d6",
            "data-color-hex": "1",
            "class": " ".join(["color-picker__hex", *INPUT_CLASSES]),
        }
        if attrs:
            if "class" in attrs:
                extra["class"] = f"{extra['class']} {attrs.pop('class')}"
            extra.update(attrs)
        super().__init__(attrs=extra)

    def format_value(self, value):
        value = super().format_value(value)
        if not value:
            return "#000000"
        value = str(value).strip()
        if len(value) == 6 and not value.startswith("#"):
            value = f"#{value}"
        return value.lower() if value.startswith("#") and len(value) == 7 else value


class ColorPickerField(forms.CharField):
    widget = ColorPickerWidget
