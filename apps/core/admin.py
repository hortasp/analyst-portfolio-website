from django.contrib import admin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin

from .admin_base import BaseAdmin, TranslatableBaseAdmin
from .models import ContactMessage, NavSection, Page, SiteSettings, SocialLink, Tag, ThemeSettings
from .widgets import ColorPickerWidget

THEME_COLOR_FIELDS = {
    "primary_color",
    "accent_color",
    "background_color",
    "surface_color",
    "text_color",
    "muted_color",
    "dark_background_color",
    "dark_surface_color",
    "dark_text_color",
    "dark_muted_color",
}


class SingletonAdminMixin:
    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = self.model.load()
        return redirect(
            reverse(f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change", args=[obj.pk])
        )


@admin.register(SiteSettings)
class SiteSettingsAdmin(SingletonAdminMixin, TranslatableBaseAdmin):
    fieldsets = [
        (
            _("Identity"),
            {
                "fields": [
                    "owner_name",
                    "headline",
                    "bio",
                    "avatar",
                    "location",
                    "availability",
                    "cv_pdf",
                ]
            },
        ),
        (_("Contact"), {"fields": ["contact_email"]}),
        (
            _("Splash page"),
            {
                "fields": ["splash_enabled", "splash_message"],
                "description": _(
                    "Replace the public site with a single message. "
                    "Set the message for each language using the language tabs."
                ),
            },
        ),
        (
            _("Footer and SEO"),
            {"fields": ["footer_text", "seo_description", "og_image", "analytics_snippet"]},
        ),
    ]


@admin.register(ThemeSettings)
class ThemeSettingsAdmin(SingletonAdminMixin, BaseAdmin):
    fieldsets = [
        (_("Mode"), {"fields": ["default_mode"]}),
        (
            _("Light palette"),
            {
                "fields": [
                    "primary_color",
                    "accent_color",
                    "background_color",
                    "surface_color",
                    "text_color",
                    "muted_color",
                ]
            },
        ),
        (
            _("Dark palette"),
            {
                "fields": [
                    "dark_background_color",
                    "dark_surface_color",
                    "dark_text_color",
                    "dark_muted_color",
                ]
            },
        ),
        (
            _("Typography and assets"),
            {"fields": ["font_family", "heading_font_family", "logo", "favicon", "custom_css"]},
        ),
    ]

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name in THEME_COLOR_FIELDS:
            kwargs["widget"] = ColorPickerWidget()
        return super().formfield_for_dbfield(db_field, request, **kwargs)


@admin.register(SocialLink)
class SocialLinkAdmin(BaseAdmin):
    list_display = ["label", "icon", "url", "order"]
    list_editable = ["order"]


@admin.register(Tag)
class TagAdmin(TranslatableBaseAdmin):
    list_display = ["__str__", "slug"]
    search_fields = ["slug", "translations__name"]


@admin.register(NavSection)
class NavSectionAdmin(TranslatableBaseAdmin):
    list_display = ["__str__", "key", "visible", "show_in_nav", "show_on_home", "order"]
    list_editable = ["visible", "show_in_nav", "show_on_home", "order"]
    readonly_fields = ["key"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Page)
class PageAdmin(TranslatableBaseAdmin):
    list_display = ["__str__", "slug", "show_in_nav", "published", "order"]
    list_editable = ["show_in_nav", "published", "order"]
    filter_horizontal = ["tags"]
    search_fields = ["slug", "translations__title"]


@admin.register(ContactMessage)
class ContactMessageAdmin(ModelAdmin):
    list_display = ["created", "name", "email", "subject", "emailed", "handled"]
    list_filter = ["handled", "emailed"]
    list_editable = ["handled"]
    readonly_fields = [
        "name",
        "email",
        "subject",
        "message",
        "language",
        "ip_hash",
        "emailed",
        "created",
    ]
    search_fields = ["name", "email", "subject", "message"]

    def has_add_permission(self, request):
        return False
