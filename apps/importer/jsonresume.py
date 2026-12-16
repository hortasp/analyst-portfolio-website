"""Import a JSON Resume (https://jsonresume.org/schema/) into the CV models."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from django.utils.text import slugify

from apps.core.models import SiteSettings, SocialLink
from apps.cv.models import Achievement, Education, Experience, Skill, SpokenLanguage, Tool


def parse_date(value: str | None):
    if not value:
        return None
    parts = str(value).split("-")
    try:
        if len(parts) == 1:
            return date(int(parts[0]), 1, 1)
        if len(parts) == 2:
            return date(int(parts[0]), int(parts[1]), 1)
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except (TypeError, ValueError):
        return None


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def apply_basics(data: dict, language: str, *, update_site: bool = True):
    basics = data.get("basics") or {}
    if not update_site:
        return
    site = SiteSettings.load()
    if basics.get("name"):
        site.owner_name = basics["name"]
    if basics.get("email"):
        site.contact_email = basics["email"]
    site.set_current_language(language)
    if basics.get("label"):
        site.headline = basics["label"]
    if basics.get("summary"):
        site.bio = basics["summary"]
    location = basics.get("location") or {}
    parts = [location.get("city"), location.get("region"), location.get("countryCode")]
    site.location = ", ".join(p for p in parts if p)
    site.save()
    for order, profile in enumerate(basics.get("profiles") or [], start=1):
        url = profile.get("url") or ""
        network = (profile.get("network") or "website").lower()
        icon = network if network in dict(SocialLink.ICON_CHOICES) else "website"
        if url:
            SocialLink.objects.get_or_create(
                url=url,
                defaults={
                    "label": profile.get("network") or network,
                    "icon": icon,
                    "order": order * 10,
                },
            )


def apply_skills(data: dict, language: str):
    for order, item in enumerate(data.get("skills") or [], start=1):
        name = item.get("name") or ""
        if not name:
            continue
        slug = slugify(name)[:120]
        skill, _ = Skill.objects.get_or_create(slug=slug, defaults={"order": order * 10})
        skill.set_current_language(language)
        skill.name = name
        skill.category = item.get("level") or ""
        keywords = item.get("keywords") or []
        if keywords and not skill.description:
            skill.description = ", ".join(keywords)
        skill.save()


def apply_tools_from_skills(data: dict, language: str):
    """Optional: treat skills with keywords as tools when keyword looks like a tool name."""
    for order, item in enumerate(data.get("skills") or [], start=1):
        for kw in item.get("keywords") or []:
            slug = slugify(kw)[:120]
            if not slug:
                continue
            tool, _ = Tool.objects.get_or_create(slug=slug, defaults={"order": order * 10})
            tool.set_current_language(language)
            if not tool.safe_translation_getter("name", any_language=True):
                tool.name = kw
                tool.category = item.get("name") or ""
                tool.save()


def apply_work(data: dict, language: str):
    for order, item in enumerate(data.get("work") or [], start=1):
        org = item.get("name") or item.get("company") or "Organization"
        role = item.get("position") or item.get("title") or "Role"
        slug = slugify(f"{org}-{role}")[:120]
        exp, _ = Experience.objects.get_or_create(
            slug=slug,
            defaults={
                "organization": org,
                "order": order * 10,
                "start_date": parse_date(item.get("startDate")),
                "end_date": parse_date(item.get("endDate")),
                "organization_url": item.get("url") or "",
            },
        )
        exp.organization = org
        exp.organization_url = item.get("url") or exp.organization_url
        exp.start_date = parse_date(item.get("startDate")) or exp.start_date
        exp.end_date = parse_date(item.get("endDate"))
        exp.set_current_language(language)
        exp.role = role
        exp.location = item.get("location") or ""
        exp.context = item.get("description") or ""
        exp.description = item.get("summary") or ""
        exp.save()
        for a_order, highlight in enumerate(item.get("highlights") or [], start=1):
            ach, _ = Achievement.objects.get_or_create(experience=exp, order=a_order * 10)
            ach.set_current_language(language)
            ach.text = highlight
            ach.save()


def apply_education(data: dict, language: str):
    for order, item in enumerate(data.get("education") or [], start=1):
        institution = item.get("institution") or "Institution"
        degree = item.get("studyType") or item.get("area") or "Degree"
        slug = slugify(f"{institution}-{degree}")[:120]
        edu, _ = Education.objects.get_or_create(
            slug=slug,
            defaults={
                "institution": institution,
                "order": order * 10,
                "start_date": parse_date(item.get("startDate")),
                "end_date": parse_date(item.get("endDate")),
                "date_display": "year",
            },
        )
        edu.institution = institution
        edu.institution_url = item.get("url") or ""
        edu.start_date = parse_date(item.get("startDate")) or edu.start_date
        edu.end_date = parse_date(item.get("endDate")) or edu.end_date
        edu.set_current_language(language)
        edu.degree = degree
        edu.field = item.get("area") or ""
        edu.description = "\n".join(item.get("courses") or [])
        edu.save()


def apply_languages(data: dict, language: str):
    for order, item in enumerate(data.get("languages") or [], start=1):
        name = item.get("language") or ""
        if not name:
            continue
        lang, _ = SpokenLanguage.objects.get_or_create(order=order * 10)
        # Prefer matching by translated name when possible
        for existing in SpokenLanguage.objects.all():
            if existing.t("name").lower() == name.lower():
                lang = existing
                break
        lang.set_current_language(language)
        lang.name = name
        lang.level = item.get("fluency") or ""
        lang.published = True
        lang.save()


def import_jsonresume(
    path: Path, language: str, *, as_tools: bool = False, update_site: bool = True
) -> dict:
    data = load(path)
    apply_basics(data, language, update_site=update_site)
    apply_skills(data, language)
    if as_tools:
        apply_tools_from_skills(data, language)
    apply_work(data, language)
    apply_education(data, language)
    apply_languages(data, language)
    return {
        "skills": Skill.objects.count(),
        "experiences": Experience.objects.count(),
        "education": Education.objects.count(),
        "languages": SpokenLanguage.objects.count(),
    }
