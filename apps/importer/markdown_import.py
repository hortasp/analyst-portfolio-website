"""Apply an ImportProfile to a directory of Markdown files with YAML front-matter."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from django.utils.text import slugify

from apps.core.models import Tag
from apps.cv.models import Experience
from apps.portfolio.models import Study
from apps.stories.models import Story

from .models import ImportProfile

TARGETS = {
    "story": Story,
    "study": Study,
    "page": None,  # resolved lazily to avoid circular imports at module import time
}

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)


@dataclass
class Section:
    heading: str
    level: int
    body: str


@dataclass
class PlannedItem:
    path: Path
    slug: str
    meta: dict
    fields: dict
    tags: list[str] = field(default_factory=list)
    experience_name: str | None = None
    skip_reason: str | None = None


def parse_front_matter(text: str) -> tuple[dict, str]:
    match = FRONT_MATTER.match(text.replace("\r\n", "\n"))
    if not match:
        return {}, text
    meta = yaml.safe_load(match.group(1)) or {}
    if not isinstance(meta, dict):
        meta = {}
    return meta, match.group(2)


def split_sections(body: str, level: int) -> tuple[str, list[Section]]:
    pattern = re.compile(rf"^(#{{{level}}})\s+(.+?)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(body))
    if not matches:
        return body.strip(), []
    preamble = body[: matches[0].start()].strip()
    sections = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        sections.append(
            Section(
                heading=match.group(2).strip(), level=level, body=body[match.end() : end].strip()
            )
        )
    return preamble, sections


def rule_for(profile: ImportProfile, heading: str):
    for rule in profile.rules.all():
        if re.search(rule.heading_pattern, heading, re.IGNORECASE):
            return rule
    return None


def apply_rules(profile: ImportProfile, preamble: str, sections: list[Section]) -> dict:
    buckets = {"body": [], "summary": [], "deep_dive": []}

    def add(action: str, heading: str | None, text: str, rename: str = ""):
        if not text.strip() or action == "strip":
            return
        target = {
            "keep_as_body": "body",
            "keep_as_summary": "summary",
            "keep_as_deep_dive": "deep_dive",
        }.get(action)
        if not target:
            return
        if heading and target != "summary":
            title = rename or heading
            buckets[target].append(f"## {title}\n\n{text}".strip())
        else:
            buckets[target].append(text.strip())

    add(profile.preamble_action, None, preamble)
    for section in sections:
        rule = rule_for(profile, section.heading)
        action = rule.action if rule else profile.default_action
        rename = rule.rename_to if rule else ""
        add(action, section.heading, section.body, rename)

    return {
        "body": "\n\n".join(buckets["body"]).strip(),
        "summary": "\n\n".join(buckets["summary"]).strip(),
        "deep_dive": "\n\n".join(buckets["deep_dive"]).strip(),
    }


def matches_filters(meta: dict, filters: dict) -> bool:
    for key, expected in (filters or {}).items():
        actual = meta.get(key)
        if isinstance(expected, list):
            if actual not in expected:
                return False
        elif actual != expected:
            return False
    return True


def plan_file(profile: ImportProfile, path: Path, root: Path) -> PlannedItem:
    text = path.read_text(encoding="utf-8")
    meta, body = parse_front_matter(text)
    rel = path.relative_to(root)
    slug_source = meta.get("slug") or meta.get("title") or path.stem
    slug = slugify(str(slug_source))[:120] or slugify(path.stem)
    item = PlannedItem(
        path=path,
        slug=slug,
        meta=meta,
        fields={},
        skip_reason=None
        if matches_filters(meta, profile.filters)
        else f"filters {profile.filters}",
    )
    if item.skip_reason:
        return item

    preamble, sections = split_sections(body, profile.heading_level)
    parts = apply_rules(profile, preamble, sections)
    mapping = profile.mapping()
    fields = {}
    for fm_key, model_field in mapping.items():
        if model_field in {"tags", "experience"}:
            continue
        if fm_key in meta and meta[fm_key] not in (None, ""):
            fields[model_field] = meta[fm_key]
    if "title" not in fields:
        fields["title"] = meta.get("title") or path.stem.replace("-", " ").replace("_", " ")
    if "summary" not in fields and parts["summary"]:
        fields["summary"] = parts["summary"][:2000]
    if "description" not in fields and profile.target == "study" and parts["summary"]:
        fields["description"] = parts["summary"][:2000]
    if profile.target == "story":
        fields["body"] = parts["body"]
        fields["deep_dive"] = parts["deep_dive"]
        if parts["summary"] and "summary" not in fields:
            fields["summary"] = parts["summary"][:2000]
    elif profile.target == "study":
        fields["body"] = parts["body"]
        if parts["summary"] and "description" not in fields:
            fields["description"] = parts["summary"][:2000]
    else:
        fields["body"] = parts["body"]
        if parts["summary"] and "summary" not in fields:
            fields["summary"] = parts["summary"][:2000]

    tags_key = next((k for k, v in mapping.items() if v == "tags"), "tags")
    raw_tags = meta.get(tags_key) or []
    if isinstance(raw_tags, str):
        raw_tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
    item.tags = [slugify(str(t)) for t in raw_tags if t]
    exp_key = next((k for k, v in mapping.items() if v == "experience"), "company")
    item.experience_name = meta.get(exp_key) or None
    item.fields = fields
    item.meta["_rel"] = str(rel)
    return item


def iter_files(root: Path, profile: ImportProfile) -> list[Path]:
    files = sorted(root.glob(profile.source_glob))
    if profile.exclude_glob:
        excluded = set(root.glob(profile.exclude_glob))
        files = [f for f in files if f not in excluded]
    return [f for f in files if f.is_file() and f.suffix.lower() in {".md", ".markdown"}]


def target_model(profile: ImportProfile):
    if profile.target == "page":
        from apps.core.models import Page

        return Page
    return TARGETS[profile.target]


def apply_item(profile: ImportProfile, item: PlannedItem, *, dry_run: bool = False) -> str:
    if item.skip_reason:
        return f"skip {item.path.name}: {item.skip_reason}"
    model = target_model(profile)
    existing = model.objects.filter(slug=item.slug).first()
    if existing and not profile.overwrite:
        return f"skip {item.slug}: exists"
    if dry_run:
        return (
            f"{'update' if existing else 'create'} {model.__name__} {item.slug} ← {item.path.name}"
        )

    obj = existing or model(slug=item.slug)
    obj.published = profile.publish
    if hasattr(obj, "order") and not existing:
        obj.order = 0
    if obj.pk:
        # Drop stale parler/locmem entries that can skip real INSERTs on a fresh test DB.
        from parler.cache import _delete_cached_translations

        _delete_cached_translations(obj)
    # Master row first so translations can point at it.
    if not obj.pk:
        obj.save()
    obj.set_current_language(profile.language)
    translated = set(obj._parler_meta.get_translated_fields())
    shared = {f.name for f in obj._meta.get_fields()} - translated
    for key, value in item.fields.items():
        if key in shared or key in translated:
            setattr(obj, key, value if value is not None else "")
    obj.save()
    # Ensure the translation row exists even if parler thought it was unmodified.
    translation = obj.get_translation(profile.language)
    if translation.pk is None or translation.is_modified:
        translation.master = obj
        translation.save()
    elif not type(translation).objects.filter(pk=translation.pk).exists():
        translation.pk = None
        translation.master = obj
        translation.save()

    tag_objs = []
    for slug in item.tags:
        t, _ = Tag.objects.get_or_create(slug=slug)
        t.set_current_language(profile.language)
        if not t.safe_translation_getter("name", any_language=True):
            t.name = slug.replace("-", " ")
            t.save()
        tag_objs.append(t)
    if hasattr(obj, "tags"):
        obj.tags.set(tag_objs)

    if item.experience_name and hasattr(obj, "experience"):
        exp = Experience.objects.filter(organization__iexact=item.experience_name).first()
        if exp:
            obj.experience = exp
            obj.save(update_fields=["experience"])

    return f"{'updated' if existing else 'created'} {model.__name__} {item.slug}"
