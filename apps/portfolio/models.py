from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from parler.models import TranslatedFields

from apps.core.artifacts import plain_text
from apps.core.fields import MarkdownField
from apps.cv.models import ContentModel, Experience

from .extract import extract_text


def validate_size(file):
    limit = settings.STUDY_MAX_UPLOAD_MB * 1024 * 1024
    if file and file.size > limit:
        raise ValidationError(
            _("File is larger than %(mb)s MB.") % {"mb": settings.STUDY_MAX_UPLOAD_MB}
        )


class Study(ContentModel):
    date = models.DateField(_("date"), null=True, blank=True)
    featured = models.BooleanField(_("featured"), default=False)
    experience = models.ForeignKey(
        Experience,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="studies",
        verbose_name=_("experience"),
    )
    file = models.FileField(
        _("file (PDF or HTML)"),
        upload_to="studies/",
        blank=True,
        validators=[FileExtensionValidator(["pdf", "html", "htm"]), validate_size],
        help_text=_("HTML files are shown in a sandboxed frame; make them self-contained."),
    )
    cover = models.ImageField(_("cover image"), upload_to="studies/covers/", blank=True)
    external_url = models.URLField(_("external link"), blank=True)
    extracted_text = models.TextField(_("extracted text"), blank=True, editable=False)
    translations = TranslatedFields(
        title=models.CharField(_("title"), max_length=200),
        description=models.TextField(_("description"), blank=True),
        body=MarkdownField(
            _("body"),
            blank=True,
            help_text=_("Markdown with optional ```chart, ```table and ```resources blocks."),
        ),
    )

    class Meta(ContentModel.Meta):
        ordering = ["-featured", "order", "-date", "id"]
        verbose_name = _("study")
        verbose_name_plural = _("studies")

    def __str__(self):
        return self.t("title", self.slug)

    @property
    def file_kind(self):
        if not self.file:
            return ""
        return "pdf" if Path(self.file.name).suffix.lower() == ".pdf" else "html"

    def get_absolute_url(self):
        return reverse("study_detail", args=[self.slug])

    def get_file_url(self):
        return reverse("study_file", args=[self.slug]) if self.file else ""

    def save(self, *args, **kwargs):
        if not self.file:
            self.extracted_text = ""
        else:
            previous = None
            if self.pk:
                previous = (
                    type(self).objects.filter(pk=self.pk).values_list("file", flat=True).first()
                )
            if self.file.name != previous or not self.extracted_text:
                self.extracted_text = extract_text(self.file)
        super().save(*args, **kwargs)

    def search_document(self):
        return {
            "title": self.t("title"),
            "summary": self.t("description"),
            "body": "\n".join(
                filter(None, [plain_text(self.t("body")), self.extracted_text[:200_000]])
            ),
        }
