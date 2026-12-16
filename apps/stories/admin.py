from django.contrib import admin

from apps.core.admin_base import ContentAdmin

from .models import Story


@admin.register(Story)
class StoryAdmin(ContentAdmin):
    list_display = ["__str__", "experience", "featured", "order", "published"]
    list_filter = ["published", "featured", "experience"]
    filter_horizontal = ["tags", "skills", "tools"]
    autocomplete_fields = ["experience"]
    fieldsets = [
        (None, {"fields": ["title", "summary", "body", "deep_dive"]}),
        ("Links", {"fields": ["experience", "date", "skills", "tools", "tags"]}),
        ("Publishing", {"fields": ["slug", "featured", "order", "published"]}),
    ]
