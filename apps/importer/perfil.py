"""Import CV + locked interview stories from a Perfil Profesional folder."""

from __future__ import annotations

from pathlib import Path

from apps.importer.markdown_import import apply_item, iter_files, plan_file
from apps.importer.models import ImportProfile, SectionRule
from apps.importer.perfil_cv import apply_cv, parse_cv_markdown
from apps.search.index import rebuild_index

PROFILE_SLUG = "perfil-locked-stories"

STORY_RULES = [
    (r"60.?90|memorize|recommended", "keep_as_body", "", 10),
    (r"short version|versi[oó]n corta|30.?40", "keep_as_summary", "", 20),
    (r"if they dig|dig|deep.?dive|si preguntan", "keep_as_deep_dive", "If they dig", 30),
    (r"trigger", "strip", "", 40),
    (r"replaces|not the lead|what this story shows", "strip", "", 50),
    (r"challenge", "strip", "", 60),
    (r"pitfall|live pitfall", "strip", "", 70),
    (r"notes|raw facts", "strip", "", 80),
]


def ensure_locked_profile(*, publish: bool = False) -> ImportProfile:
    profile, _ = ImportProfile.objects.update_or_create(
        slug=PROFILE_SLUG,
        defaults={
            "name": "Perfil locked stories",
            "target": "story",
            "source_glob": "content/06-entrevistas/02-historias/**/*.md",
            "exclude_glob": "**/_index.md",
            "language": "en",
            "filters": {"status": "locked"},
            "field_mapping": {
                "title": "title",
                "description": "summary",
                "tags": "tags",
                "company": "experience",
            },
            "preamble_action": "strip",
            "default_action": "strip",
            "heading_level": 2,
            "publish": publish,
            "overwrite": True,
        },
    )
    if not profile.rules.exists():
        for pattern, action, rename, order in STORY_RULES:
            SectionRule.objects.create(
                profile=profile,
                heading_pattern=pattern,
                action=action,
                rename_to=rename,
                order=order,
            )
    return profile


def find_cv_files(root: Path) -> dict[str, Path]:
    cv_dir = root / "content" / "cv"
    mapping = {}
    en = cv_dir / "CV_Pedro_Carrera_Hortas.md"
    es = cv_dir / "CV_Pedro_Carrera_Hortas_ES.md"
    if en.is_file():
        mapping["en"] = en
    if es.is_file():
        mapping["es"] = es
    # Generic fallback: any CV_*.md without _ES as en, *_ES.md as es
    if not mapping and cv_dir.is_dir():
        for path in sorted(cv_dir.glob("CV_*.md")):
            if path.name.endswith("_ES.md"):
                mapping.setdefault("es", path)
            else:
                mapping.setdefault("en", path)
    return mapping


def import_perfil(root: Path, *, dry_run: bool = False, publish: bool = False) -> list[str]:
    root = root.expanduser().resolve()
    lines: list[str] = []
    if not root.is_dir():
        raise FileNotFoundError(root)

    cvs = find_cv_files(root)
    if not cvs:
        lines.append("warning: no CV markdown found under content/cv/")
    for language, path in cvs.items():
        planned = parse_cv_markdown(path.read_text(encoding="utf-8"))
        lines.append(
            f"{'dry-run ' if dry_run else ''}CV {language}: {planned.owner_name} "
            f"({len(planned.experiences)} jobs, {len(planned.skills)} skills)"
        )
        if not dry_run:
            apply_cv(planned, language, publish=publish, update_site=True)

    profile = ensure_locked_profile(publish=publish)
    if dry_run:
        # Don't persist publish flag changes during dry-run beyond ensure — reset if needed
        pass
    else:
        profile.publish = publish
        profile.save(update_fields=["publish"])

    files = iter_files(root, profile)
    if not files:
        lines.append("warning: no story files matched the locked profile glob")
    for path in files:
        item = plan_file(profile, path, root)
        result = apply_item(profile, item, dry_run=dry_run)
        lines.append(result)

    if not dry_run:
        rebuild_index()
        lines.append("search index rebuilt")
    return lines
