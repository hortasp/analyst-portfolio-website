"""Load the packaged persona seed so a fresh install has real content to browse.

Content lives in apps/core/seed/persona.json (generated once from a private CV source).
Ongoing edits happen in the Django admin — this command is for bootstrap / CI only.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.agent.models import AgentConfig, DataSource
from apps.core.models import NavSection, Page, SiteSettings, SocialLink, Tag, ThemeSettings
from apps.core.signals import ensure_defaults
from apps.cv.models import (
    Achievement,
    Certification,
    Education,
    Experience,
    Skill,
    SpokenLanguage,
    Tool,
)
from apps.portfolio.models import Study
from apps.stories.models import Story

SEED_DIR = Path(__file__).resolve().parents[2] / "seed"
SEED_PATH = SEED_DIR / "persona.json"


def set_tr(obj, lang, **fields):
    """Set translated fields for one language and save (parler needs a save per language)."""
    obj.set_current_language(lang)
    for key, value in fields.items():
        setattr(obj, key, value)
    obj.save()


def tag(slug, names):
    obj, _ = Tag.objects.get_or_create(slug=slug)
    for lang, name in names.items():
        if lang in settings.SITE_LANGUAGES:
            set_tr(obj, lang, name=name)
    return obj


def parse_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    parts = str(value).split("-")
    try:
        return date(int(parts[0]), int(parts[1]) if len(parts) > 1 else 1, 1)
    except (TypeError, ValueError):
        return None


def load_seed() -> dict:
    return json.loads(SEED_PATH.read_text(encoding="utf-8"))


class Command(BaseCommand):
    help = "Load the packaged persona seed (idempotent). Edit content afterwards in the admin."

    def add_arguments(self, parser):
        parser.add_argument(
            "--flush-content",
            action="store_true",
            help="Delete existing CV/story/study/page content before loading.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        ensure_defaults()
        seed = load_seed()

        if options["flush_content"]:
            Story.objects.all().delete()
            Study.objects.all().delete()
            Achievement.objects.all().delete()
            Experience.objects.all().delete()
            Skill.objects.all().delete()
            Tool.objects.all().delete()
            Education.objects.all().delete()
            Certification.objects.all().delete()
            SpokenLanguage.objects.all().delete()
            Page.objects.exclude(slug="docs").delete()
            Tag.objects.all().delete()

        site_data = seed["site"]
        site = SiteSettings.load()
        site.owner_name = site_data["owner_name"]
        site.contact_email = site_data.get("contact_email") or ""
        site.save()
        for lang in settings.SITE_LANGUAGES:
            fields = site_data.get(lang) or site_data.get("en") or {}
            set_tr(
                site,
                lang,
                headline=fields.get("headline", ""),
                bio=fields.get("bio", ""),
                location=fields.get("location", ""),
                availability=fields.get("availability", ""),
                footer_text=fields.get("footer_text", site.owner_name),
                seo_description=fields.get("seo_description", ""),
            )

        theme = ThemeSettings.load()
        theme.primary_color = "#0f2744"
        theme.accent_color = "#0f6b5c"
        theme.surface_color = "#f3f4f6"
        theme.text_color = "#121417"
        theme.muted_color = "#5c6570"
        theme.font_family = '"Source Sans 3", "Segoe UI", sans-serif'
        theme.heading_font_family = '"Source Serif 4", Georgia, serif'
        theme.save()

        SocialLink.objects.get_or_create(
            label="GitHub",
            defaults={"url": "https://github.com/", "icon": "github", "order": 10},
        )
        SocialLink.objects.get_or_create(
            label="LinkedIn",
            defaults={"url": "https://www.linkedin.com/", "icon": "linkedin", "order": 20},
        )

        cv_en = seed["cv_en"]
        cv_es = seed.get("cv_es") or {}
        experiences_by_org = self._load_cv(cv_en, cv_es)
        self._load_stories(seed.get("stories") or [], experiences_by_org)
        self._load_docs_and_agent(site.owner_name)

        from apps.search.index import rebuild_index

        count = rebuild_index()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seed loaded for {site.owner_name}. Search index: {count} documents."
            )
        )

    def _load_cv(self, cv_en: dict, cv_es: dict) -> dict[str, Experience]:
        # Skills + tools from the EN skill list (same labels in both languages).
        for order, name in enumerate(cv_en.get("skills") or [], start=1):
            slug = slugify(name)[:120]
            if not slug:
                continue
            skill, _ = Skill.objects.get_or_create(
                slug=slug, defaults={"order": order * 10, "published": True}
            )
            skill.order = order * 10
            skill.published = True
            skill.save()
            set_tr(skill, "en", name=name, category="Core", description="")
            if "es" in settings.SITE_LANGUAGES:
                es_name = name
                es_skills = cv_es.get("skills") or []
                if order - 1 < len(es_skills):
                    es_name = es_skills[order - 1]
                set_tr(skill, "es", name=es_name, category="Core", description="")

            tool, _ = Tool.objects.get_or_create(
                slug=slug, defaults={"order": order * 10, "published": True}
            )
            tool.order = order * 10
            tool.published = True
            tool.save()
            set_tr(tool, "en", name=name, category="Stack", description="")
            if "es" in settings.SITE_LANGUAGES:
                set_tr(tool, "es", name=es_name, category="Stack", description="")

        # Spoken languages
        es_langs = cv_es.get("languages") or []
        for order, item in enumerate(cv_en.get("languages") or [], start=1):
            name = item["name"]
            level = item.get("level") or ""
            lang_obj = None
            for candidate in SpokenLanguage.objects.all():
                if candidate.safe_translation_getter("name", any_language=True) == name:
                    lang_obj = candidate
                    break
            if lang_obj is None:
                lang_obj = SpokenLanguage(order=order * 10, published=True)
            lang_obj.order = order * 10
            lang_obj.published = True
            lang_obj.save()
            set_tr(lang_obj, "en", name=name, level=level)
            if "es" in settings.SITE_LANGUAGES:
                es_item = es_langs[order - 1] if order - 1 < len(es_langs) else item
                set_tr(
                    lang_obj,
                    "es",
                    name=es_item.get("name", name),
                    level=es_item.get("level", level),
                )

        experiences_by_org: dict[str, Experience] = {}
        es_exps = cv_es.get("experiences") or []
        for order, item in enumerate(cv_en.get("experiences") or [], start=1):
            org = item["organization"]
            role = item.get("role") or "Role"
            slug = slugify(f"{org}-{role}")[:120]
            exp, _ = Experience.objects.get_or_create(
                slug=slug,
                defaults={
                    "organization": org,
                    "order": order * 10,
                    "published": True,
                    "start_date": parse_date(item.get("start_date")),
                    "end_date": parse_date(item.get("end_date")),
                },
            )
            exp.organization = org
            exp.order = order * 10
            exp.published = True
            exp.start_date = parse_date(item.get("start_date")) or exp.start_date
            exp.end_date = parse_date(item.get("end_date"))
            exp.save()
            set_tr(
                exp,
                "en",
                role=role,
                location=item.get("location") or "",
                context=item.get("context") or "",
                description="",
            )
            es_item = es_exps[order - 1] if order - 1 < len(es_exps) else {}
            if "es" in settings.SITE_LANGUAGES:
                set_tr(
                    exp,
                    "es",
                    role=es_item.get("role") or role,
                    location=es_item.get("location") or item.get("location") or "",
                    context=es_item.get("context") or item.get("context") or "",
                    description="",
                )

            existing = list(exp.achievements.order_by("order", "id"))
            en_ach = item.get("achievements") or []
            es_ach = (es_item.get("achievements") or []) if es_item else []
            for a_order, text in enumerate(en_ach, start=1):
                if a_order - 1 < len(existing):
                    ach = existing[a_order - 1]
                else:
                    ach = Achievement(experience=exp, order=a_order * 10)
                ach.order = a_order * 10
                ach.save()
                set_tr(ach, "en", text=text)
                if "es" in settings.SITE_LANGUAGES:
                    set_tr(
                        ach,
                        "es",
                        text=es_ach[a_order - 1] if a_order - 1 < len(es_ach) else text,
                    )
            experiences_by_org[org] = exp

        es_edu = cv_es.get("education") or []
        for order, item in enumerate(cv_en.get("education") or [], start=1):
            degree = item["degree"]
            institution = item["institution"]
            slug = slugify(f"{degree}-{institution}")[:120]
            edu, _ = Education.objects.get_or_create(
                slug=slug,
                defaults={
                    "institution": institution,
                    "order": order * 10,
                    "published": True,
                    "end_date": parse_date(item.get("end_date")),
                    "date_display": "year",
                },
            )
            edu.institution = institution
            edu.order = order * 10
            edu.published = True
            edu.end_date = parse_date(item.get("end_date")) or edu.end_date
            edu.save()
            set_tr(edu, "en", degree=degree, field="", description="")
            if "es" in settings.SITE_LANGUAGES:
                es_item = es_edu[order - 1] if order - 1 < len(es_edu) else item
                set_tr(
                    edu,
                    "es",
                    degree=es_item.get("degree") or degree,
                    field="",
                    description="",
                )

        return experiences_by_org

    def _load_stories(self, stories: list[dict], experiences_by_org: dict[str, Experience]):
        for order, item in enumerate(stories, start=1):
            slug = item["slug"]
            en = item.get("en") or {}
            story, _ = Story.objects.get_or_create(
                slug=slug,
                defaults={
                    "order": item.get("order") or order * 10,
                    "published": True,
                    "featured": bool(item.get("featured")),
                },
            )
            story.order = item.get("order") or order * 10
            story.published = True
            story.featured = bool(item.get("featured"))
            company = item.get("company") or ""
            if company and company in experiences_by_org:
                story.experience = experiences_by_org[company]
            story.save()
            set_tr(
                story,
                "en",
                title=en.get("title") or slug,
                summary=en.get("summary") or "",
                body=en.get("body") or "",
                deep_dive=en.get("deep_dive") or "",
            )
            # Stories are authored in English; copy into ES so both languages render until edited in admin.
            if "es" in settings.SITE_LANGUAGES:
                set_tr(
                    story,
                    "es",
                    title=en.get("title") or slug,
                    summary=en.get("summary") or "",
                    body=en.get("body") or "",
                    deep_dive=en.get("deep_dive") or "",
                )

            tag_objs = []
            for raw in item.get("tags") or []:
                tslug = slugify(str(raw))[:120]
                if not tslug:
                    continue
                t = tag(tslug, {"en": str(raw).replace("-", " "), "es": str(raw).replace("-", " ")})
                tag_objs.append(t)
            if tag_objs:
                story.tags.set(tag_objs)

    def _docs_body(self, language: str, owner_name: str) -> str:
        path = SEED_DIR / f"docs_{language}.md"
        text = path.read_text(encoding="utf-8")
        repo_url = settings.PROJECT_SOURCE_URL
        author = settings.PROJECT_SOURCE_AUTHOR
        blurb = {
            "en": (
                f"the [source repository]({repo_url}) by {author} holds install, deploy, "
                "and contributor guides."
            ),
            "es": (
                f"el [repositorio fuente]({repo_url}) de {author} guarda instalación, "
                "despliegue y guías para contribuidores."
            ),
        }.get(language, "")
        return text.replace("{repo_blurb}", blurb).replace("{owner_name}", owner_name)

    def _load_docs_and_agent(self, owner_name: str):
        docs, _ = Page.objects.get_or_create(
            slug="docs",
            defaults={"published": True, "show_in_nav": False, "order": 0},
        )
        docs.published = True
        docs.save()
        set_tr(
            docs,
            "en",
            title="About this project",
            summary="How this portfolio product works — sections, admin, and the AI assistant.",
            body=self._docs_body("en", owner_name),
        )
        if "es" in settings.SITE_LANGUAGES:
            set_tr(
                docs,
                "es",
                title="Sobre este proyecto",
                summary="Cómo funciona este portfolio — secciones, admin y el asistente de IA.",
                body=self._docs_body("es", owner_name),
            )

        agent = AgentConfig.load()
        agent.enabled = False
        agent.rate_limit = agent.rate_limit or "20/h"
        agent.history_messages = 12
        agent.save()
        set_tr(
            agent,
            "en",
            persona="Be concise, factual and friendly. Prefer short answers with links.",
            welcome_message=f"Ask about {owner_name}’s experience, skills, stories or open data.",
            example_questions=(
                "What did they do with dbt?\n"
                "Show me stories about experimentation\n"
                "How does this portfolio site work?"
            ),
        )
        if "es" in settings.SITE_LANGUAGES:
            set_tr(
                agent,
                "es",
                persona="Sé conciso, factual y cercano. Prefiere respuestas cortas con enlaces.",
                welcome_message=(
                    f"Pregunta por la experiencia, competencias, historias o datos abiertos de {owner_name}."
                ),
                example_questions=(
                    "¿Qué hicieron con dbt?\n"
                    "Muéstrame historias de experimentación\n"
                    "¿Cómo funciona este portfolio?"
                ),
            )

        for order, (slug, name, connector, description) in enumerate(
            [
                ("cis", "CIS", "cis", "Spanish public-opinion surveys, questions and series."),
                ("ine", "INE", "ine", "Spanish official statistics (operations and tables)."),
                (
                    "datos-gob",
                    "datos.gob.es",
                    "datosgob",
                    "National open-data catalogue. Use as a last resort for discovery.",
                ),
            ],
            start=1,
        ):
            DataSource.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "kind": "builtin",
                    "connector": connector,
                    "enabled": False,
                    "description": description,
                    "order": order * 10,
                    "cache_ttl": 86400,
                },
            )

        for section in NavSection.objects.filter(key="agent"):
            set_tr(
                section,
                "en",
                intro="The assistant is off until you set an API key in Agent configuration.",
            )
            if "es" in settings.SITE_LANGUAGES:
                set_tr(
                    section,
                    "es",
                    intro="El asistente está apagado hasta que configures una API key.",
                )
