"""Portable JSON dump of all content (no media binary blobs — media paths only)."""

from __future__ import annotations

import json
from pathlib import Path

from django.apps import apps
from django.core import serializers
from django.db.models import FileField, ImageField

CONTENT_MODELS = [
    "core.SiteSettings",
    "core.ThemeSettings",
    "core.SocialLink",
    "core.Tag",
    "core.NavSection",
    "core.Page",
    "cv.Skill",
    "cv.Tool",
    "cv.Experience",
    "cv.Achievement",
    "cv.Education",
    "cv.Certification",
    "cv.SpokenLanguage",
    "stories.Story",
    "portfolio.Study",
    "agent.AgentConfig",
    "agent.DataSource",
    "importer.ImportProfile",
    "importer.SectionRule",
]


def _collect_media(obj, media_root: Path) -> list[str]:
    paths = []
    for field in obj._meta.get_fields():
        if isinstance(field, FileField | ImageField):
            file = getattr(obj, field.name)
            if file and file.name:
                paths.append(file.name)
    return paths


def export_content(dest: Path) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    media_names = []
    for label in CONTENT_MODELS:
        model = apps.get_model(label)
        # Include parler translation models when present
        objects = list(model.objects.all())
        translation = getattr(model, "_parler_meta", None)
        if translation is not None:
            objects.extend(list(translation.root_model.objects.all()))
        for obj in objects:
            media_names.extend(_collect_media(obj, dest))
        (dest / f"{label.replace('.', '_')}.json").write_text(
            serializers.serialize("json", objects, use_natural_foreign_keys=False), encoding="utf-8"
        )
    manifest = {"models": CONTENT_MODELS, "media": sorted(set(media_names))}
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def import_content(source: Path, *, flush: bool = False) -> int:
    from django.core.management import call_command

    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    count = 0
    for label in manifest["models"]:
        path = source / f"{label.replace('.', '_')}.json"
        if not path.exists():
            continue
        if flush:
            apps.get_model(label).objects.all().delete()
        call_command("loaddata", str(path), verbosity=0)
        count += 1
    return count
