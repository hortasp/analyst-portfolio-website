from django.contrib import admin

from apps.core.admin_base import ContentAdmin

from .models import Study


@admin.register(Study)
class StudyAdmin(ContentAdmin):
    list_display = ["__str__", "file_kind", "date", "featured", "order", "published"]
    list_filter = ["published", "featured"]
    readonly_fields = ["extracted_preview"]
    autocomplete_fields = ["experience"]
    fieldsets = [
        (None, {"fields": ["title", "description", "body"]}),
        ("Files and links", {"fields": ["file", "cover", "external_url", "extracted_preview"]}),
        ("Links", {"fields": ["experience", "date", "tags"]}),
        ("Publishing", {"fields": ["slug", "featured", "order", "published"]}),
    ]

    @admin.display(description="Extracted text (used by search and the assistant)")
    def extracted_preview(self, obj):
        text = obj.extracted_text or ""
        return (text[:600] + "…") if len(text) > 600 else text or "—"
