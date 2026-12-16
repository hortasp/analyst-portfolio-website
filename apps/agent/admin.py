import os

from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline

from apps.core.admin import SingletonAdminMixin
from apps.core.admin_base import BaseAdmin, TranslatableBaseAdmin

from .models import AgentConfig, Conversation, DailyUsage, DataSource, Message, ToolCallLog


@admin.register(AgentConfig)
class AgentConfigAdmin(SingletonAdminMixin, TranslatableBaseAdmin):
    readonly_fields = ["key_status"]
    fieldsets = [
        (_("Status"), {"fields": ["enabled", "key_status"]}),
        (
            _("Provider"),
            {
                "fields": [
                    "provider",
                    "base_url",
                    "model",
                    "api_key_env",
                    "temperature",
                    "max_output_tokens",
                    "request_timeout",
                ],
                "description": _(
                    "Pick DeepSeek or OpenAI to fill URL, model, and env var name. "
                    "Custom leaves those fields editable for any OpenAI-compatible API."
                ),
            },
        ),
        (
            _("Behaviour"),
            {
                "fields": [
                    "persona",
                    "welcome_message",
                    "example_questions",
                    "system_prompt_template",
                    "routing_instructions",
                ]
            },
        ),
        (
            _("Limits"),
            {
                "fields": [
                    "max_tool_iterations",
                    "history_messages",
                    "daily_token_budget",
                    "rate_limit",
                    "retention_days",
                ]
            },
        ),
    ]

    @admin.display(description=_("API key"))
    def key_status(self, obj):
        if os.environ.get(obj.api_key_env or ""):
            return _("Found in environment variable %(name)s") % {"name": obj.api_key_env}
        return _("Missing: set %(name)s in the server environment") % {"name": obj.api_key_env}


@admin.register(DataSource)
class DataSourceAdmin(BaseAdmin):
    list_display = ["name", "slug", "kind", "connector", "enabled", "order"]
    list_editable = ["enabled", "order"]
    fieldsets = [
        (None, {"fields": ["name", "slug", "kind", "enabled", "order"]}),
        (_("Built-in connector"), {"fields": ["connector"]}),
        (_("Remote MCP server"), {"fields": ["mcp_url", "auth_header_env"]}),
        (_("Model hints and caching"), {"fields": ["description", "cache_ttl"]}),
    ]


class ToolCallInline(TabularInline):
    model = ToolCallLog
    extra = 0
    can_delete = False
    fields = ["tool", "arguments", "duration_ms", "error", "result_preview"]
    readonly_fields = fields


@admin.register(Message)
class MessageAdmin(ModelAdmin):
    list_display = [
        "created",
        "role",
        "short_text",
        "prompt_tokens",
        "completion_tokens",
        "has_error",
    ]
    list_filter = ["role"]
    readonly_fields = [
        "conversation",
        "role",
        "text",
        "blocks",
        "prompt_tokens",
        "completion_tokens",
        "error",
        "created",
    ]
    inlines = [ToolCallInline]

    def has_add_permission(self, request):
        return False

    @admin.display(description=_("text"))
    def short_text(self, obj):
        return obj.text[:80]

    @admin.display(boolean=True, description=_("error"))
    def has_error(self, obj):
        return bool(obj.error)


class MessageInline(TabularInline):
    model = Message
    extra = 0
    can_delete = False
    fields = ["role", "text", "prompt_tokens", "completion_tokens", "error"]
    readonly_fields = fields
    show_change_link = True


@admin.register(Conversation)
class ConversationAdmin(ModelAdmin):
    list_display = ["created", "__str__", "language"]
    readonly_fields = ["id", "language", "ip_hash", "created"]
    inlines = [MessageInline]

    def has_add_permission(self, request):
        return False


@admin.register(DailyUsage)
class DailyUsageAdmin(ModelAdmin):
    list_display = ["date", "requests", "prompt_tokens", "completion_tokens", "total_tokens"]
    readonly_fields = ["date", "requests", "prompt_tokens", "completion_tokens"]

    def has_add_permission(self, request):
        return False
