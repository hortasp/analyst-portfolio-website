from django.db import models
from django.utils.translation import gettext_lazy as _

ACTION_CHOICES = [
    ("keep_as_body", _("Keep as body")),
    ("keep_as_summary", _("Keep as summary")),
    ("keep_as_deep_dive", _("Keep as deep dive")),
    ("strip", _("Strip")),
]


class ImportProfile(models.Model):
    TARGET_CHOICES = [("story", _("Story")), ("study", _("Study")), ("page", _("Page"))]
    name = models.CharField(_("name"), max_length=120)
    slug = models.SlugField(_("slug"), unique=True)
    target = models.CharField(_("target"), max_length=10, choices=TARGET_CHOICES, default="story")
    source_glob = models.CharField(
        _("file pattern"),
        max_length=200,
        default="**/*.md",
        help_text=_("Relative to the directory passed to the command."),
    )
    exclude_glob = models.CharField(
        _("exclude pattern"), max_length=200, default="**/_index.md", blank=True
    )
    language = models.CharField(_("content language"), max_length=10, default="en")
    filters = models.JSONField(
        _("front-matter filters"),
        default=dict,
        blank=True,
        help_text=_('Only import files whose front-matter matches, e.g. {"status": "published"}.'),
    )
    field_mapping = models.JSONField(
        _("front-matter mapping"),
        blank=True,
        default=dict,
        help_text=_(
            'Front-matter key → model field, e.g. {"title": "title", "description": "summary", "tags": "tags", "company": "experience"}. '
            "“experience” matches an Experience by organization name."
        ),
    )
    preamble_action = models.CharField(
        _("text before the first heading"),
        max_length=20,
        choices=ACTION_CHOICES,
        default="keep_as_body",
    )
    default_action = models.CharField(
        _("headings without a rule"), max_length=20, choices=ACTION_CHOICES, default="keep_as_body"
    )
    heading_level = models.PositiveSmallIntegerField(
        _("section heading level"), default=2, help_text=_("2 means sections start at “## ”.")
    )
    publish = models.BooleanField(_("publish imported items"), default=False)
    overwrite = models.BooleanField(_("overwrite existing items"), default=True)

    class Meta:
        verbose_name = _("import profile")
        verbose_name_plural = _("import profiles")

    def __str__(self):
        return self.name

    def mapping(self):
        return self.field_mapping or {"title": "title", "description": "summary", "tags": "tags"}


class SectionRule(models.Model):
    profile = models.ForeignKey(ImportProfile, on_delete=models.CASCADE, related_name="rules")
    heading_pattern = models.CharField(
        _("heading pattern"),
        max_length=200,
        help_text=_("Case-insensitive regular expression matched against the heading text."),
    )
    action = models.CharField(_("action"), max_length=20, choices=ACTION_CHOICES)
    rename_to = models.CharField(
        _("rename heading to"),
        max_length=200,
        blank=True,
        help_text=_("Optional public heading for kept sections."),
    )
    order = models.PositiveIntegerField(
        _("order"), default=0, help_text=_("The first matching rule wins.")
    )

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("section rule")
        verbose_name_plural = _("section rules")

    def __str__(self):
        return f"{self.heading_pattern} → {self.action}"
