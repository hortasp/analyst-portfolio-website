from django.db import models
from django.urls import reverse
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _
from parler.models import TranslatableModel, TranslatedFields

from apps.core.fields import MarkdownField
from apps.core.models import PublishedManager, Tag, Translated

DATE_DISPLAY = [("year", _("Year")), ("month", _("Month and year"))]


class ContentModel(Translated, TranslatableModel):
    slug = models.SlugField(_("slug"), max_length=120, unique=True)
    order = models.PositiveIntegerField(_("order"), default=0)
    published = models.BooleanField(_("published"), default=True)
    tags = models.ManyToManyField(
        Tag, blank=True, related_name="%(app_label)s_%(class)s_set", verbose_name=_("tags")
    )
    updated = models.DateTimeField(auto_now=True)

    objects = PublishedManager()

    class Meta:
        abstract = True
        ordering = ["order", "id"]

    def is_public(self):
        return self.published

    def tag_list(self):
        return list(self.tags.all())


def format_period(start, end, display="month"):
    if not start and not end:
        return ""
    fmt = "Y" if display == "year" else "M Y"
    start_s = date_format(start, fmt) if start else ""
    end_s = date_format(end, fmt) if end else str(_("Present"))
    return f"{start_s} – {end_s}" if start_s else end_s


class Skill(ContentModel):
    level = models.PositiveSmallIntegerField(_("level (1–5)"), null=True, blank=True)
    translations = TranslatedFields(
        name=models.CharField(_("name"), max_length=120),
        category=models.CharField(_("category"), max_length=120, blank=True),
        description=MarkdownField(_("description"), blank=True),
    )

    class Meta(ContentModel.Meta):
        verbose_name = _("skill")
        verbose_name_plural = _("skills")

    def __str__(self):
        return self.t("name", self.slug)

    def get_absolute_url(self):
        return reverse("skill_detail", args=[self.slug])

    def search_document(self):
        return {
            "title": self.t("name"),
            "summary": self.t("category"),
            "body": self.t("description"),
        }


class Tool(ContentModel):
    url = models.URLField(_("website"), blank=True)
    level = models.PositiveSmallIntegerField(_("level (1–5)"), null=True, blank=True)
    translations = TranslatedFields(
        name=models.CharField(_("name"), max_length=120),
        category=models.CharField(_("category"), max_length=120, blank=True),
        description=MarkdownField(_("description"), blank=True),
    )

    class Meta(ContentModel.Meta):
        verbose_name = _("tool")
        verbose_name_plural = _("tools")

    def __str__(self):
        return self.t("name", self.slug)

    def get_absolute_url(self):
        return reverse("tool_detail", args=[self.slug])

    def search_document(self):
        return {
            "title": self.t("name"),
            "summary": self.t("category"),
            "body": self.t("description"),
        }


class Experience(ContentModel):
    organization = models.CharField(_("organization"), max_length=200)
    organization_url = models.URLField(_("organization website"), blank=True)
    start_date = models.DateField(_("start date"), null=True, blank=True)
    end_date = models.DateField(
        _("end date"), null=True, blank=True, help_text=_("Leave empty for a current position.")
    )
    date_display = models.CharField(
        _("date display"), max_length=10, choices=DATE_DISPLAY, default="month"
    )
    skills = models.ManyToManyField(
        Skill, blank=True, related_name="experiences", verbose_name=_("skills")
    )
    tools = models.ManyToManyField(
        Tool, blank=True, related_name="experiences", verbose_name=_("tools")
    )
    translations = TranslatedFields(
        role=models.CharField(_("role"), max_length=200),
        location=models.CharField(_("location"), max_length=200, blank=True),
        context=models.CharField(
            _("context"),
            max_length=400,
            blank=True,
            help_text=_("One line about the organization or team."),
        ),
        description=MarkdownField(_("description"), blank=True),
    )

    class Meta(ContentModel.Meta):
        ordering = ["order", "-start_date", "id"]
        verbose_name = _("experience")
        verbose_name_plural = _("experience")

    def __str__(self):
        return f"{self.t('role')} · {self.organization}"

    @property
    def period(self):
        return format_period(self.start_date, self.end_date, self.date_display)

    def get_absolute_url(self):
        return reverse("experience_detail", args=[self.slug])

    def search_document(self):
        achievements = "\n".join(a.t("text") for a in self.achievements.all())
        return {
            "title": f"{self.t('role')} · {self.organization}",
            "summary": self.t("context"),
            "body": "\n".join(
                filter(None, [self.t("description"), achievements, self.t("location")])
            ),
        }


class Achievement(Translated, TranslatableModel):
    experience = models.ForeignKey(
        Experience, on_delete=models.CASCADE, related_name="achievements"
    )
    order = models.PositiveIntegerField(_("order"), default=0)
    tags = models.ManyToManyField(
        Tag, blank=True, related_name="achievements", verbose_name=_("tags")
    )
    translations = TranslatedFields(
        text=MarkdownField(_("text")),
    )

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("achievement")
        verbose_name_plural = _("achievements")

    def __str__(self):
        return self.t("text")[:80]


class Education(ContentModel):
    institution = models.CharField(_("institution"), max_length=200)
    institution_url = models.URLField(_("institution website"), blank=True)
    start_date = models.DateField(_("start date"), null=True, blank=True)
    end_date = models.DateField(_("end date"), null=True, blank=True)
    date_display = models.CharField(
        _("date display"), max_length=10, choices=DATE_DISPLAY, default="year"
    )
    translations = TranslatedFields(
        degree=models.CharField(_("degree"), max_length=200),
        field=models.CharField(_("field of study"), max_length=200, blank=True),
        description=MarkdownField(_("description"), blank=True),
    )

    class Meta(ContentModel.Meta):
        ordering = ["order", "-end_date", "id"]
        verbose_name = _("education")
        verbose_name_plural = _("education")

    def __str__(self):
        return f"{self.t('degree')} · {self.institution}"

    @property
    def period(self):
        if self.start_date:
            return format_period(self.start_date, self.end_date, self.date_display)
        return format_period(None, self.end_date, self.date_display) if self.end_date else ""

    def get_absolute_url(self):
        return reverse("education_detail", args=[self.slug])

    def search_document(self):
        return {
            "title": f"{self.t('degree')} · {self.institution}",
            "summary": self.t("field"),
            "body": self.t("description"),
        }


class Certification(ContentModel):
    issuer = models.CharField(_("issuer"), max_length=200, blank=True)
    date = models.DateField(_("date"), null=True, blank=True)
    url = models.URLField(_("credential URL"), blank=True)
    translations = TranslatedFields(
        name=models.CharField(_("name"), max_length=200),
    )

    class Meta(ContentModel.Meta):
        ordering = ["order", "-date", "id"]
        verbose_name = _("certification")
        verbose_name_plural = _("certifications")

    def __str__(self):
        return self.t("name", self.slug)

    def get_absolute_url(self):
        return reverse("education") + f"#cert-{self.slug}"

    def search_document(self):
        return {"title": self.t("name"), "summary": self.issuer, "body": ""}


class SpokenLanguage(Translated, TranslatableModel):
    order = models.PositiveIntegerField(_("order"), default=0)
    published = models.BooleanField(_("published"), default=True)
    translations = TranslatedFields(
        name=models.CharField(_("language"), max_length=80),
        level=models.CharField(_("level"), max_length=80, blank=True),
    )

    objects = PublishedManager()

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("spoken language")
        verbose_name_plural = _("spoken languages")

    def __str__(self):
        return self.t("name")
