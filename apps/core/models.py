from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from parler.managers import TranslatableManager, TranslatableQuerySet
from parler.models import TranslatableModel, TranslatedFields

from .fields import MarkdownField

hex_color = RegexValidator(r"^#[0-9a-fA-F]{6}$", _("Use a hex colour like #1a2b3c."))


class PublishedQuerySet(TranslatableQuerySet):
    def published(self):
        return self.filter(published=True)


PublishedManager = TranslatableManager.from_queryset(PublishedQuerySet)


class SingletonMixin:
    """Single-row configuration models (always pk=1)."""

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        return (0, {})

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Translated:
    """Shortcut to read a translated field with fallback to any language."""

    def t(self, field: str, default: str = "") -> str:
        value = self.safe_translation_getter(field, any_language=True)
        return value if value not in (None, "") else default


class SiteSettings(SingletonMixin, Translated, TranslatableModel):
    owner_name = models.CharField(_("owner name"), max_length=120, default="Your Name")
    avatar = models.ImageField(_("avatar"), upload_to="site/", blank=True)
    contact_email = models.EmailField(
        _("contact email"),
        blank=True,
        help_text=_("Receives contact-form messages. Never shown on the site."),
    )
    og_image = models.ImageField(_("social preview image"), upload_to="site/", blank=True)
    analytics_snippet = models.TextField(
        _("analytics snippet"),
        blank=True,
        help_text=_("Raw HTML inserted in <head> (e.g. a privacy-friendly analytics script)."),
    )
    splash_enabled = models.BooleanField(
        _("show splash page"),
        default=False,
        help_text=_(
            "When enabled, visitors see only the splash message instead of the site. "
            "Admin and health checks stay available."
        ),
    )
    translations = TranslatedFields(
        headline=models.CharField(_("headline"), max_length=200, blank=True),
        bio=MarkdownField(_("bio"), blank=True),
        location=models.CharField(_("location"), max_length=120, blank=True),
        availability=models.CharField(_("availability"), max_length=200, blank=True),
        footer_text=models.CharField(_("footer text"), max_length=300, blank=True),
        seo_description=models.CharField(_("SEO description"), max_length=300, blank=True),
        cv_pdf=models.FileField(_("CV (PDF)"), upload_to="cv/", blank=True),
        splash_message=models.CharField(
            _("splash message"),
            max_length=300,
            blank=True,
            help_text=_('Shown on the splash page, e.g. "Coming soon" or "Down for maintenance".'),
        ),
    )

    class Meta:
        verbose_name = _("site settings")
        verbose_name_plural = _("site settings")

    def __str__(self):
        return str(_("Site settings"))


class ThemeSettings(SingletonMixin, models.Model):
    MODE_CHOICES = [
        ("auto", _("Follow the visitor's system")),
        ("light", _("Light")),
        ("dark", _("Dark")),
    ]
    default_mode = models.CharField(
        _("default mode"), max_length=10, choices=MODE_CHOICES, default="auto"
    )
    primary_color = models.CharField(
        _("primary"), max_length=7, default="#0f2744", validators=[hex_color]
    )
    accent_color = models.CharField(
        _("accent"), max_length=7, default="#0f6b5c", validators=[hex_color]
    )
    background_color = models.CharField(
        _("background"), max_length=7, default="#ffffff", validators=[hex_color]
    )
    surface_color = models.CharField(
        _("surface"), max_length=7, default="#f3f4f6", validators=[hex_color]
    )
    text_color = models.CharField(
        _("text"), max_length=7, default="#121417", validators=[hex_color]
    )
    muted_color = models.CharField(
        _("muted text"), max_length=7, default="#5c6570", validators=[hex_color]
    )
    dark_background_color = models.CharField(
        _("dark background"), max_length=7, default="#0e1116", validators=[hex_color]
    )
    dark_surface_color = models.CharField(
        _("dark surface"), max_length=7, default="#171b22", validators=[hex_color]
    )
    dark_text_color = models.CharField(
        _("dark text"), max_length=7, default="#e6e8ec", validators=[hex_color]
    )
    dark_muted_color = models.CharField(
        _("dark muted text"), max_length=7, default="#9aa3b2", validators=[hex_color]
    )
    font_family = models.CharField(
        _("body font stack"),
        max_length=200,
        default='"Source Sans 3", "Segoe UI", sans-serif',
    )
    heading_font_family = models.CharField(
        _("heading font stack"),
        max_length=200,
        default='"Source Serif 4", Georgia, serif',
    )
    logo = models.ImageField(_("logo"), upload_to="site/", blank=True)
    favicon = models.ImageField(_("favicon"), upload_to="site/", blank=True)
    custom_css = models.TextField(_("custom CSS"), blank=True)

    class Meta:
        verbose_name = _("theme")
        verbose_name_plural = _("theme")

    def __str__(self):
        return str(_("Theme"))


class SocialLink(models.Model):
    ICON_CHOICES = [
        ("github", "GitHub"),
        ("gitlab", "GitLab"),
        ("linkedin", "LinkedIn"),
        ("x", "X"),
        ("mastodon", "Mastodon"),
        ("bluesky", "Bluesky"),
        ("email", _("Email")),
        ("website", _("Website")),
        ("scholar", "Google Scholar"),
        ("orcid", "ORCID"),
        ("kaggle", "Kaggle"),
        ("medium", "Medium"),
        ("youtube", "YouTube"),
        ("rss", "RSS"),
    ]
    label = models.CharField(_("label"), max_length=60)
    url = models.CharField(_("URL"), max_length=300, help_text=_("https://… or mailto:…"))
    icon = models.CharField(_("icon"), max_length=20, choices=ICON_CHOICES, default="website")
    order = models.PositiveIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("social link")
        verbose_name_plural = _("social links")

    def __str__(self):
        return self.label


class Tag(Translated, TranslatableModel):
    slug = models.SlugField(_("slug"), max_length=80, unique=True)
    translations = TranslatedFields(
        name=models.CharField(_("name"), max_length=80),
    )

    objects = TranslatableManager()

    class Meta:
        ordering = ["slug"]
        verbose_name = _("tag")
        verbose_name_plural = _("tags")

    def __str__(self):
        return self.t("name", self.slug)

    @property
    def display_name(self):
        return self.t("name", self.slug)

    def get_absolute_url(self):
        return reverse("tag", args=[self.slug])


class NavSection(Translated, TranslatableModel):
    KEY_CHOICES = [
        ("skills", _("Skills")),
        ("tools", _("Tools")),
        ("experience", _("Experience")),
        ("education", _("Education")),
        ("certifications", _("Certifications")),
        ("languages", _("Languages")),
        ("stories", _("Stories")),
        ("portfolio", _("Portfolio")),
        ("agent", _("Assistant")),
        ("contact", _("Contact")),
        ("docs", _("Docs")),
    ]
    key = models.CharField(_("key"), max_length=20, choices=KEY_CHOICES, unique=True)
    visible = models.BooleanField(
        _("visible"),
        default=True,
        help_text=_("Hidden sections disappear from the site, search and agent."),
    )
    show_in_nav = models.BooleanField(_("show in menu"), default=True)
    show_on_home = models.BooleanField(_("show on home"), default=True)
    order = models.PositiveIntegerField(_("order"), default=0)
    translations = TranslatedFields(
        label=models.CharField(_("label"), max_length=60),
        intro=models.TextField(
            _("intro"), blank=True, help_text=_("Optional text shown at the top of the section.")
        ),
    )

    objects = TranslatableManager()

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("section")
        verbose_name_plural = _("sections")

    def __str__(self):
        return self.t("label", self.get_key_display())

    @property
    def display_label(self):
        return self.t("label", str(self.get_key_display()))

    @property
    def url_name(self):
        return {
            "skills": "skills",
            "tools": "tools",
            "experience": "experience_list",
            "education": "education",
            "certifications": "education",
            "languages": "home",
            "stories": "story_list",
            "portfolio": "study_list",
            "agent": "agent",
            "contact": "contact",
            "docs": "docs",
        }[self.key]

    def get_absolute_url(self):
        return reverse(self.url_name)


class Page(Translated, TranslatableModel):
    slug = models.SlugField(
        _("slug"),
        max_length=80,
        unique=True,
        help_text=_("The page with slug “docs” is shown at /docs/."),
    )
    show_in_nav = models.BooleanField(_("show in menu"), default=False)
    order = models.PositiveIntegerField(_("order"), default=0)
    published = models.BooleanField(_("published"), default=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="pages", verbose_name=_("tags"))
    updated = models.DateTimeField(auto_now=True)
    translations = TranslatedFields(
        title=models.CharField(_("title"), max_length=200),
        summary=models.CharField(_("summary"), max_length=300, blank=True),
        body=MarkdownField(_("body"), blank=True),
    )

    objects = PublishedManager()

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("page")
        verbose_name_plural = _("pages")

    def __str__(self):
        return self.t("title", self.slug)

    def get_absolute_url(self):
        if self.slug == "docs":
            return reverse("docs")
        return reverse("page", args=[self.slug])

    def is_public(self):
        return self.published

    def search_document(self):
        return {"title": self.t("title"), "summary": self.t("summary"), "body": self.t("body")}


class ContactMessage(models.Model):
    name = models.CharField(_("name"), max_length=120)
    email = models.EmailField(_("email"))
    subject = models.CharField(_("subject"), max_length=200, blank=True)
    message = models.TextField(_("message"))
    language = models.CharField(max_length=10, blank=True)
    ip_hash = models.CharField(max_length=64, blank=True)
    emailed = models.BooleanField(_("email delivered"), default=False)
    handled = models.BooleanField(_("handled"), default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
        verbose_name = _("contact message")
        verbose_name_plural = _("contact messages")

    def __str__(self):
        return f"{self.name} <{self.email}>"
