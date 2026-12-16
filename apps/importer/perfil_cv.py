"""Parse bilingual Markdown CVs from a Perfil Profesional-style folder into CV models."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from django.utils.text import slugify

from apps.core.models import SiteSettings
from apps.cv.models import Achievement, Education, Experience, Skill, SpokenLanguage, Tool

SECTION = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
EXPERIENCE_HEAD = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)
ITALIC_META = re.compile(r"^\*(.+?)\*\s*$", re.MULTILINE)
BULLET = re.compile(r"^-\s+(.+)$", re.MULTILINE)
YEAR_RANGE = re.compile(
    r"(?P<start>\d{4})\s*[–\-—]\s*(?P<end>\d{4}|Present|Actualidad|present|actualidad)",
    re.IGNORECASE,
)
PHONE = re.compile(r"\+?\d[\d\s\-()]{7,}\d")
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")

SKILL_HEADINGS = {"skills", "competencias", "competences"}
LANG_HEADINGS = {"languages", "idiomas", "langues"}
EXP_HEADINGS = {"experience", "experiencia", "expérience"}
EDU_HEADINGS = {"education", "formación", "formacion", "éducation"}
PROFILE_HEADINGS = {"profile", "perfil", "profil"}


@dataclass
class PlannedCV:
    owner_name: str = ""
    headline: str = ""
    location: str = ""
    availability: str = ""
    bio: str = ""
    skills: list[str] = field(default_factory=list)
    languages: list[tuple[str, str]] = field(default_factory=list)
    experiences: list[dict] = field(default_factory=list)
    education: list[dict] = field(default_factory=list)


def _split_sections(body: str) -> dict[str, str]:
    matches = list(SECTION.finditer(body))
    if not matches:
        return {}
    out = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        out[match.group(1).strip().lower()] = body[match.end() : end].strip()
    return out


def _parse_meta_line(line: str) -> tuple[str, str]:
    """Return (location, availability) from the contact/meta line; strip phone/email."""
    cleaned = PHONE.sub("", line)
    cleaned = EMAIL.sub("", cleaned)
    parts = [p.strip(" ·") for p in re.split(r"\s*·\s*", cleaned) if p.strip(" ·")]
    location = parts[0] if parts else ""
    availability = " · ".join(parts[1:]) if len(parts) > 1 else ""
    return location, availability


def _parse_languages(text: str) -> list[tuple[str, str]]:
    items = []
    for part in re.split(r"\s*·\s*", text.replace("\n", " ")):
        part = part.strip()
        if not part:
            continue
        match = re.match(r"^(.+?)\s*\((.+?)\)\s*$", part)
        if match:
            items.append((match.group(1).strip(), match.group(2).strip()))
        else:
            items.append((part, ""))
    return items


def _parse_date_year(value: str | None):
    if not value:
        return None
    if value.lower() in {"present", "actualidad"}:
        return None
    try:
        return date(int(value), 1, 1)
    except ValueError:
        return None


def _parse_experience(text: str) -> list[dict]:
    matches = list(EXPERIENCE_HEAD.finditer(text))
    experiences = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[match.end() : end].strip()
        head = match.group(1).strip()
        if "·" in head:
            org, role = [p.strip() for p in head.split("·", 1)]
        else:
            org, role = head, ""
        meta = ""
        meta_match = ITALIC_META.search(block)
        if meta_match:
            meta = meta_match.group(1).strip()
        start = end_date = None
        location = context = ""
        year = YEAR_RANGE.search(meta)
        if year:
            start = _parse_date_year(year.group("start"))
            end_date = _parse_date_year(year.group("end"))
            before = meta[: year.start()].strip(" ·-,")
            after = meta[year.end() :].strip(" ·-,")
            location = before
            context = after
        else:
            context = meta
        bullets = [m.group(1).strip() for m in BULLET.finditer(block)]
        experiences.append(
            {
                "organization": org,
                "role": role,
                "location": location,
                "context": context,
                "start_date": start,
                "end_date": end_date,
                "achievements": bullets,
            }
        )
    return experiences


def _parse_education(text: str) -> list[dict]:
    items = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("**"):
            continue
        match = re.match(r"\*\*(.+?)\*\*\s*—\s*(.+?)(?:\s*·\s*(\d{4}))?\s*$", line)
        if not match:
            match = re.match(r"\*\*(.+?)\*\*\s+—\s+(.+?)(?:\s*·\s*(\d{4}))?\s*$", line)
        if match:
            items.append(
                {
                    "degree": match.group(1).strip(),
                    "institution": match.group(2).strip(),
                    "end_date": _parse_date_year(match.group(3)) if match.group(3) else None,
                }
            )
    return items


def parse_cv_markdown(text: str) -> PlannedCV:
    text = text.replace("\r\n", "\n").strip()
    lines = text.splitlines()
    planned = PlannedCV()
    if lines:
        planned.owner_name = lines[0].lstrip("# ").strip()
    for line in lines[1:6]:
        stripped = line.strip()
        if stripped.startswith("**") and stripped.endswith("**"):
            planned.headline = stripped.strip("*").strip()
        elif "·" in stripped and not stripped.startswith("#"):
            planned.location, planned.availability = _parse_meta_line(stripped)
    sections = _split_sections(text)
    for key, body in sections.items():
        if key in PROFILE_HEADINGS:
            planned.bio = body.strip()
        elif key in SKILL_HEADINGS:
            planned.skills = [
                s.strip() for s in re.split(r"\s*·\s*", body.replace("\n", " ")) if s.strip()
            ]
        elif key in LANG_HEADINGS:
            planned.languages = _parse_languages(body)
        elif key in EXP_HEADINGS:
            planned.experiences = _parse_experience(body)
        elif key in EDU_HEADINGS:
            planned.education = _parse_education(body)
    return planned


def apply_cv(planned: PlannedCV, language: str, *, publish: bool = True, update_site: bool = True):
    if update_site:
        site = SiteSettings.load()
        if planned.owner_name:
            site.owner_name = planned.owner_name
        site.set_current_language(language)
        if planned.headline:
            site.headline = planned.headline
        if planned.bio:
            site.bio = planned.bio
        if planned.location:
            site.location = planned.location
        if planned.availability:
            site.availability = planned.availability
        site.save()

    for order, name in enumerate(planned.skills, start=1):
        slug = slugify(name)[:120]
        if not slug:
            continue
        # Heuristic: short tech names → tools; longer phrases stay skills. Keep both for simple lists.
        skill, _ = Skill.objects.get_or_create(
            slug=slug, defaults={"order": order * 10, "published": publish}
        )
        skill.published = publish
        skill.set_current_language(language)
        skill.name = name
        skill.category = "Core"
        skill.save()
        tool, _ = Tool.objects.get_or_create(
            slug=slug, defaults={"order": order * 10, "published": publish}
        )
        tool.published = publish
        tool.set_current_language(language)
        tool.name = name
        tool.category = "Stack"
        tool.save()

    for order, (name, level) in enumerate(planned.languages, start=1):
        lang = None
        for candidate in SpokenLanguage.objects.all():
            if candidate.safe_translation_getter("name", any_language=True) == name:
                lang = candidate
                break
        if lang is None:
            lang = SpokenLanguage(order=order * 10, published=publish)
        lang.order = order * 10
        lang.published = publish
        lang.set_current_language(language)
        lang.name = name
        lang.level = level
        lang.save()

    for order, item in enumerate(planned.experiences, start=1):
        org = item["organization"]
        role = item["role"] or "Role"
        slug = slugify(f"{org}-{role}")[:120]
        exp, _ = Experience.objects.get_or_create(
            slug=slug,
            defaults={
                "organization": org,
                "order": order * 10,
                "published": publish,
                "start_date": item.get("start_date"),
                "end_date": item.get("end_date"),
            },
        )
        exp.organization = org
        exp.order = order * 10
        exp.published = publish
        exp.start_date = item.get("start_date") or exp.start_date
        exp.end_date = item.get("end_date")
        exp.set_current_language(language)
        exp.role = role
        exp.location = item.get("location") or ""
        exp.context = item.get("context") or ""
        exp.save()
        # Replace achievements for this language on re-import (idempotent by order).
        existing = list(exp.achievements.order_by("order", "id"))
        for a_order, text in enumerate(item.get("achievements") or [], start=1):
            if a_order - 1 < len(existing):
                ach = existing[a_order - 1]
            else:
                ach = Achievement(experience=exp, order=a_order * 10)
            ach.order = a_order * 10
            ach.set_current_language(language)
            ach.text = text
            ach.save()

    for order, item in enumerate(planned.education, start=1):
        degree = item["degree"]
        institution = item["institution"]
        slug = slugify(f"{degree}-{institution}")[:120]
        edu, _ = Education.objects.get_or_create(
            slug=slug,
            defaults={"order": order * 10, "published": publish, "end_date": item.get("end_date")},
        )
        edu.published = publish
        edu.order = order * 10
        edu.end_date = item.get("end_date") or edu.end_date
        edu.set_current_language(language)
        edu.degree = degree
        edu.institution = institution
        edu.save()

    return planned
