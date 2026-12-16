"""Tools that read the portfolio content. Only published items in visible sections are exposed."""

from apps.core.artifacts import plain_text
from apps.core.models import NavSection
from apps.core.sections import LOADERS
from apps.search.index import search
from apps.search.registry import KINDS, get_public_object, visible_kinds

from . import Tool


def _doc_dict(doc):
    return {
        "kind": doc.kind,
        "slug": doc.slug,
        "title": doc.title,
        "summary": (doc.summary or "")[:300],
        "url": doc.url,
        "tags": doc.tag_slugs.split(),
        **({"match": doc.snippet} if getattr(doc, "snippet", None) else {}),
    }


def search_content(query: str = "", kinds=None, tags=None, limit: int = 8):
    limit = max(1, min(int(limit or 8), 15))
    results = search(query, kinds=kinds or None, tags=tags or None, limit=limit)
    return {"results": [_doc_dict(d) for d in results], "count": len(results)}


def list_tags():
    from django.utils import translation

    from apps.core.views import tag_cloud

    tags, _ = tag_cloud(translation.get_language(), limit=200)
    return {"tags": [{"slug": t.slug, "name": t.display_name, "items": t.count} for t in tags]}


def _related(obj, kind):
    related = {}
    if kind == "experience":
        related["achievements"] = [a.t("text") for a in obj.achievements.all()]
        related["stories"] = [
            {"slug": s.slug, "title": s.t("title")} for s in obj.stories.filter(published=True)
        ]
        related["studies"] = [
            {"slug": s.slug, "title": s.t("title")} for s in obj.studies.filter(published=True)
        ]
        related["skills"] = [s.t("name") for s in obj.skills.filter(published=True)]
        related["tools"] = [t.t("name") for t in obj.tools.filter(published=True)]
        related["period"] = obj.period
    elif kind in {"story", "study"} and getattr(obj, "experience_id", None):
        exp = obj.experience
        related["experience"] = {"slug": exp.slug, "title": str(exp), "period": exp.period}
    elif kind in {"skill", "tool"}:
        related["experiences"] = [
            {"slug": e.slug, "title": str(e)} for e in obj.experiences.filter(published=True)
        ]
    return related


def get_item(kind: str, slug: str):
    obj = get_public_object(kind, slug)
    if obj is None:
        return {"error": f"No published {kind} with slug '{slug}'."}
    doc = obj.search_document()
    return {
        "kind": kind,
        "slug": slug,
        "title": doc["title"],
        "summary": doc.get("summary", ""),
        "content": plain_text(doc.get("body", ""))[:8000],
        "url": obj.get_absolute_url(),
        "tags": [t.slug for t in obj.tags.all()],
        **_related(obj, kind),
    }


def get_section(key: str):
    if not NavSection.objects.filter(key=key, visible=True).exists() or key not in LOADERS:
        return {"error": f"Section '{key}' is not available."}
    data = LOADERS[key]()
    if key == "skills":
        return {
            cat or "General": [s.t("name") for s in items]
            for cat, items in data["skill_groups"].items()
        }
    if key == "tools":
        return {
            cat or "General": [t.t("name") for t in items]
            for cat, items in data["tool_groups"].items()
        }
    if key == "experience":
        return {
            "experience": [
                {
                    "slug": e.slug,
                    "role": e.t("role"),
                    "organization": e.organization,
                    "period": e.period,
                    "context": e.t("context"),
                }
                for e in data["experiences"]
            ]
        }
    if key == "education":
        return {
            "education": [
                {
                    "slug": e.slug,
                    "degree": e.t("degree"),
                    "institution": e.institution,
                    "period": e.period,
                }
                for e in data["education"]
            ]
        }
    if key == "certifications":
        return {
            "certifications": [
                {"name": c.t("name"), "issuer": c.issuer} for c in data["certifications"]
            ]
        }
    if key == "languages":
        return {
            "languages": [
                {"language": lang.t("name"), "level": lang.t("level")}
                for lang in data["spoken_languages"]
            ]
        }
    if key == "stories":
        return {
            "stories": [
                {"slug": s.slug, "title": s.t("title"), "summary": s.t("summary")[:200]}
                for s in data["stories"]
            ]
        }
    if key == "portfolio":
        return {
            "studies": [
                {"slug": s.slug, "title": s.t("title"), "description": s.t("description")[:200]}
                for s in data["studies"]
            ]
        }
    return {"error": "Nothing to list."}


def site_tools() -> list[Tool]:
    kinds = visible_kinds()
    sections = [k for k in LOADERS if k != "agent"]
    return [
        Tool(
            "search_content",
            "Full-text search over the portfolio (experience, skills, tools, education, "
            "stories, studies, pages). Returns kind, slug, title, summary and tags.",
            {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Keywords. May be empty if tags are given.",
                    },
                    "kinds": {"type": "array", "items": {"type": "string", "enum": kinds}},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Tag slugs from list_tags.",
                    },
                    "limit": {"type": "integer", "minimum": 1, "maximum": 15},
                },
            },
            search_content,
        ),
        Tool(
            "list_tags",
            "List all tags with how many items use them.",
            {"type": "object", "properties": {}},
            list_tags,
        ),
        Tool(
            "get_item",
            "Read the full content of one item found with search_content.",
            {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": list(KINDS)},
                    "slug": {"type": "string"},
                },
                "required": ["kind", "slug"],
            },
            get_item,
        ),
        Tool(
            "get_section",
            "Get a compact overview of a whole CV section.",
            {
                "type": "object",
                "properties": {"key": {"type": "string", "enum": sections}},
                "required": ["key"],
            },
            get_section,
        ),
    ]
