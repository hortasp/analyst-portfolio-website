"""Optional: regenerate apps/core/seed/persona.json from a private Perfil Profesional tree.

Not used at runtime. Prefer `load_demo` + Django admin for day-to-day content.
"""

from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify

from apps.importer.markdown_import import apply_rules, parse_front_matter, split_sections
from apps.importer.perfil import STORY_RULES
from apps.importer.perfil_cv import parse_cv_markdown

SEED_OUT = Path(__file__).resolve().parents[3] / "core" / "seed" / "persona.json"


class _Rule:
    def __init__(self, pattern, action, rename, order):
        self.heading_pattern = pattern
        self.action = action
        self.rename_to = rename
        self.order = order


class _Rules:
    def __init__(self, rules):
        self._rules = rules

    def all(self):
        return self._rules


class _Profile:
    preamble_action = "strip"
    default_action = "strip"
    heading_level = 2

    def __init__(self):
        self.rules = _Rules([_Rule(*row) for row in STORY_RULES])


class Command(BaseCommand):
    help = (
        "One-off helper: convert a Perfil Profesional folder into apps/core/seed/persona.json. "
        "Does not write to the database. Runtime seeding uses load_demo."
    )

    def add_arguments(self, parser):
        parser.add_argument("path", type=str, help="Root of the Perfil Profesional tree")
        parser.add_argument(
            "--write",
            action="store_true",
            help=f"Write {SEED_OUT} (otherwise print a summary only)",
        )

    def handle(self, *args, **options):
        root = Path(options["path"]).expanduser().resolve()
        if not root.is_dir():
            raise CommandError(f"Not a directory: {root}")

        en_path = root / "content" / "cv" / "CV_Pedro_Carrera_Hortas.md"
        es_path = root / "content" / "cv" / "CV_Pedro_Carrera_Hortas_ES.md"
        if not en_path.is_file():
            raise CommandError(f"Missing {en_path}")
        en = parse_cv_markdown(en_path.read_text(encoding="utf-8"))
        es = parse_cv_markdown(es_path.read_text(encoding="utf-8")) if es_path.is_file() else en

        def cv_dump(planned):
            return {
                "owner_name": planned.owner_name,
                "headline": planned.headline,
                "location": planned.location,
                "availability": planned.availability,
                "bio": planned.bio,
                "skills": planned.skills,
                "languages": [{"name": n, "level": level} for n, level in planned.languages],
                "experiences": [
                    {
                        **{
                            k: (v.isoformat() if hasattr(v, "isoformat") else v)
                            for k, v in item.items()
                            if k != "achievements"
                        },
                        "achievements": item["achievements"],
                    }
                    for item in planned.experiences
                ],
                "education": [
                    {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in item.items()}
                    for item in planned.education
                ],
            }

        profile = _Profile()
        stories = []
        hist = root / "content" / "06-entrevistas" / "02-historias"
        company_map = {
            "Biblio": "Biblio Inc.",
            "AbeBooks": "AbeBooks (Amazon)",
            "DocPlanner": "DocPlanner",
            "CCA": "Centro Ciudadano de Autoevaluación (CCA)",
        }
        featured = {
            "analytics-from-zero",
            "gross-profit-discounts-loyalty",
            "in-house-ab-testing-system",
            "ltv-attribution-paid-ads",
            "how-you-work",
        }
        for path in sorted(hist.rglob("*.md")):
            if path.name.startswith("_"):
                continue
            meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
            if meta.get("status") != "locked":
                continue
            preamble, sections = split_sections(body, 2)
            parts = apply_rules(profile, preamble, sections)
            title = meta.get("title") or path.stem
            slug = slugify(str(title))[:120]
            company = company_map.get(meta.get("company") or "", meta.get("company") or "")
            stories.append(
                {
                    "slug": slug,
                    "order": int(meta.get("order") or 0),
                    "company": company,
                    "tags": meta.get("tags") or [],
                    "featured": slug in featured,
                    "en": {
                        "title": title,
                        "summary": (meta.get("description") or parts.get("summary") or "")[:2000],
                        "body": parts.get("body") or "",
                        "deep_dive": parts.get("deep_dive") or "",
                    },
                }
            )

        seed = {
            "site": {
                "owner_name": en.owner_name,
                "contact_email": "",
                "en": {
                    "headline": en.headline,
                    "bio": en.bio,
                    "location": en.location,
                    "availability": en.availability,
                    "footer_text": en.owner_name,
                    "seo_description": f"{en.owner_name} — {en.headline}",
                },
                "es": {
                    "headline": es.headline,
                    "bio": es.bio,
                    "location": es.location,
                    "availability": es.availability,
                    "footer_text": es.owner_name,
                    "seo_description": f"{es.owner_name} — {es.headline}",
                },
            },
            "cv_en": cv_dump(en),
            "cv_es": cv_dump(es),
            "stories": stories,
        }
        self.stdout.write(f"{len(stories)} locked stories, owner={en.owner_name}")
        if not options["write"]:
            self.stdout.write("Pass --write to update apps/core/seed/persona.json")
            return
        SEED_OUT.parent.mkdir(parents=True, exist_ok=True)
        SEED_OUT.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Wrote {SEED_OUT}"))
