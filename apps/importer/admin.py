from django.contrib import admin
from unfold.admin import TabularInline

from apps.core.admin_base import BaseAdmin

from .models import ImportProfile, SectionRule


class SectionRuleInline(TabularInline):
    model = SectionRule
    extra = 1
    fields = ["order", "heading_pattern", "action", "rename_to"]


@admin.register(ImportProfile)
class ImportProfileAdmin(BaseAdmin):
    list_display = ["name", "slug", "target", "language", "publish"]
    inlines = [SectionRuleInline]
    fieldsets = [
        (None, {"fields": ["name", "slug", "target", "language"]}),
        ("Files", {"fields": ["source_glob", "exclude_glob", "filters"]}),
        (
            "Mapping",
            {"fields": ["field_mapping", "heading_level", "preamble_action", "default_action"]},
        ),
        ("Result", {"fields": ["publish", "overwrite"]}),
    ]
