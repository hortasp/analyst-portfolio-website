from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from parler.models import TranslatedFields

from apps.core.fields import MarkdownField
from apps.cv.models import ContentModel, Experience, Skill, Tool


class Story(ContentModel):
    experience = models.ForeignKey(
        Experience,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stories",
        verbose_name=_("experience"),
    )
    date = models.DateField(_("date"), null=True, blank=True)
    featured = models.BooleanField(_("featured"), default=False)
    skills = models.ManyToManyField(
        Skill, blank=True, related_name="stories", verbose_name=_("skills")
    )
    tools = models.ManyToManyField(
        Tool, blank=True, related_name="stories", verbose_name=_("tools")
    )
    translations = TranslatedFields(
        title=models.CharField(_("title"), max_length=200),
        summary=models.TextField(_("summary"), blank=True),
        body=MarkdownField(_("story"), blank=True),
        deep_dive=MarkdownField(
            _("deep dive"), blank=True, help_text=_("Optional technical detail, shown collapsed.")
        ),
    )

    class Meta(ContentModel.Meta):
        ordering = ["-featured", "order", "id"]
        verbose_name = _("story")
        verbose_name_plural = _("stories")

    def __str__(self):
        return self.t("title", self.slug)

    def get_absolute_url(self):
        return reverse("story_detail", args=[self.slug])

    def search_document(self):
        org = self.experience.organization if self.experience_id else ""
        return {
            "title": self.t("title"),
            "summary": self.t("summary"),
            "body": "\n".join(filter(None, [org, self.t("body"), self.t("deep_dive")])),
        }
