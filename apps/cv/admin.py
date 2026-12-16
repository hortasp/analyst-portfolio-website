from django.contrib import admin

from apps.core.admin_base import ContentAdmin, TranslatableBaseAdmin, TranslatableStacked

from .models import Achievement, Certification, Education, Experience, Skill, SpokenLanguage, Tool


@admin.register(Skill)
class SkillAdmin(ContentAdmin):
    list_display = ["__str__", "category_display", "level", "order", "published"]
    search_fields = ["slug", "translations__name", "translations__category"]

    @admin.display(description="category")
    def category_display(self, obj):
        return obj.t("category")


@admin.register(Tool)
class ToolAdmin(SkillAdmin):
    pass


class AchievementInline(TranslatableStacked):
    model = Achievement
    extra = 0
    fields = ["text", "order", "tags"]
    filter_horizontal = ["tags"]


@admin.register(Experience)
class ExperienceAdmin(ContentAdmin):
    list_display = ["__str__", "organization", "start_date", "end_date", "order", "published"]
    search_fields = ["slug", "organization", "translations__role"]
    filter_horizontal = ["tags", "skills", "tools"]
    inlines = [AchievementInline]
    fieldsets = [
        (
            None,
            {
                "fields": [
                    "role",
                    "organization",
                    "organization_url",
                    "location",
                    "context",
                    "description",
                ]
            },
        ),
        ("Dates", {"fields": ["start_date", "end_date", "date_display"]}),
        ("Links", {"fields": ["skills", "tools", "tags"]}),
        ("Publishing", {"fields": ["slug", "order", "published"]}),
    ]


@admin.register(Education)
class EducationAdmin(ContentAdmin):
    list_display = ["__str__", "institution", "end_date", "order", "published"]
    search_fields = ["slug", "institution", "translations__degree"]


@admin.register(Certification)
class CertificationAdmin(ContentAdmin):
    list_display = ["__str__", "issuer", "date", "order", "published"]
    search_fields = ["slug", "issuer", "translations__name"]


@admin.register(SpokenLanguage)
class SpokenLanguageAdmin(TranslatableBaseAdmin):
    list_display = ["__str__", "order", "published"]
    list_editable = ["order", "published"]
