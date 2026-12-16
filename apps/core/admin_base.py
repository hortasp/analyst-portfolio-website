from django.contrib import admin, messages
from django.utils.translation import gettext_lazy as _
from parler.admin import TranslatableAdmin, TranslatableStackedInline, TranslatableTabularInline
from unfold.admin import ModelAdmin, StackedInline, TabularInline

from .fields import MarkdownField
from .widgets import MarkdownWidget

MARKDOWN_OVERRIDES = {MarkdownField: {"widget": MarkdownWidget}}


class BaseAdmin(ModelAdmin):
    formfield_overrides = MARKDOWN_OVERRIDES
    warn_unsaved_form = True


class TranslatableBaseAdmin(TranslatableAdmin, BaseAdmin):
    actions = ["draft_missing_translations"]

    @admin.action(description=_("Draft missing translations with the AI model"))
    def draft_missing_translations(self, request, queryset):
        from apps.agent.llm import AgentUnavailable
        from apps.agent.translate import draft_translations

        done = 0
        try:
            for obj in queryset:
                if draft_translations(obj):
                    done += 1
        except AgentUnavailable as exc:
            self.message_user(request, str(exc), messages.ERROR)
            return
        except Exception as exc:
            self.message_user(
                request, _("Translation failed: %(error)s") % {"error": exc}, messages.ERROR
            )
            return
        self.message_user(
            request,
            _("Drafted translations for %(n)d item(s). Review them before publishing.")
            % {"n": done},
            messages.SUCCESS,
        )


class TranslatableStacked(TranslatableStackedInline, StackedInline):
    formfield_overrides = MARKDOWN_OVERRIDES


class TranslatableTabular(TranslatableTabularInline, TabularInline):
    formfield_overrides = MARKDOWN_OVERRIDES


class ContentAdmin(TranslatableBaseAdmin):
    list_filter = ["published"]
    list_editable = ["order", "published"]
    filter_horizontal = ["tags"]
    search_fields = ["slug", "translations__title"]

    def get_prepopulated_fields(self, request, obj=None):
        return {}
