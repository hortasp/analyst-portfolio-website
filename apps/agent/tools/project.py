"""Tools that describe this portfolio software (docs, capabilities, allowlisted source)."""

from __future__ import annotations

import fnmatch
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

from apps.agent.models import AgentConfig, DataSource
from apps.core.models import NavSection, Page, SiteSettings
from apps.search.registry import visible_kinds

from . import Tool

MAX_FILE_CHARS = 12_000
MAX_SEARCH_HITS = 12
MAX_SNIPPET = 240

ALLOW_GLOBS = (
    "README.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "docs/**/*.md",
    "apps/agent/**/*.py",
    "apps/core/artifacts.py",
    "apps/core/sections.py",
    "apps/search/**/*.py",
    "apps/importer/**/*.py",
    "config/urls.py",
    "deploy/**/*.template",
    ".github/workflows/*.yml",
)

DENY_GLOBS = (
    ".env",
    ".env.*",
    "var/**",
    "**/migrations/**",
    "**/*secret*",
    "**/*credential*",
)


def _base() -> Path:
    return Path(settings.BASE_DIR).resolve()


def _normalize(rel: str) -> str | None:
    text = (rel or "").strip().replace("\\", "/")
    if not text or text.startswith("/") or ".." in text.split("/"):
        return None
    return text.lstrip("./")


def _denied(rel: str) -> bool:
    name = Path(rel).name
    for pattern in DENY_GLOBS:
        if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(name, pattern):
            return True
    return False


def _allowed(rel: str) -> bool:
    if _denied(rel):
        return False
    return any(fnmatch.fnmatch(rel, pattern) for pattern in ALLOW_GLOBS)


def _iter_allowlisted() -> list[Path]:
    root = _base()
    files: list[Path] = []
    seen: set[Path] = set()
    for pattern in ALLOW_GLOBS:
        for path in root.glob(pattern):
            if not path.is_file():
                continue
            try:
                rel = path.resolve().relative_to(root).as_posix()
            except ValueError:
                continue
            if not _allowed(rel) or path in seen:
                continue
            seen.add(path)
            files.append(path)
    return sorted(files, key=lambda p: p.as_posix())


def _read_file(rel: str) -> dict:
    normalized = _normalize(rel)
    if not normalized:
        return {"error": "invalid_path", "path": rel}
    if not _allowed(normalized):
        return {"error": "not_allowlisted", "path": normalized}
    path = (_base() / normalized).resolve()
    try:
        path.relative_to(_base())
    except ValueError:
        return {"error": "outside_base", "path": normalized}
    if not path.is_file():
        return {"error": "not_found", "path": normalized}
    text = path.read_text(encoding="utf-8", errors="replace")
    truncated = len(text) > MAX_FILE_CHARS
    return {
        "path": normalized,
        "content": text[:MAX_FILE_CHARS],
        "truncated": truncated,
        "chars": len(text),
    }


def list_capabilities():
    config = AgentConfig.load()
    site = SiteSettings.load()
    sections = [
        {"key": s.key, "label": s.display_label, "in_nav": s.show_in_nav, "on_home": s.show_on_home}
        for s in NavSection.objects.filter(visible=True)
    ]
    return {
        "owner": site.owner_name,
        "repo_url": settings.PROJECT_SOURCE_URL,
        "project_author": settings.PROJECT_SOURCE_AUTHOR,
        "agent_enabled": config.enabled,
        "provider": config.provider,
        "model": config.model,
        "rate_limit": config.rate_limit,
        "daily_token_budget": config.daily_token_budget,
        "sections": sections,
        "searchable_kinds": visible_kinds(),
        "docs_url": "/docs/",
    }


def list_data_sources():
    rows = []
    for source in DataSource.objects.filter(enabled=True):
        host = ""
        if source.mcp_url:
            host = urlparse(source.mcp_url).netloc
        rows.append(
            {
                "name": source.name,
                "slug": source.slug,
                "kind": source.kind,
                "connector": source.connector or "",
                "mcp_host": host,
                "description": source.description or "",
            }
        )
    return {"data_sources": rows, "count": len(rows)}


def list_tools():
    from . import build_tools

    tools = build_tools()
    return {
        "tools": [
            {"name": t.name, "group": t.group, "description": t.description} for t in tools.values()
        ],
        "count": len(tools),
    }


def get_project_docs():
    page = Page.objects.published().filter(slug="docs").first()
    docs_page = None
    if page:
        docs_page = {
            "slug": page.slug,
            "title": page.t("title"),
            "summary": (page.t("summary") or "")[:500],
            "url": "/docs/",
            "body_excerpt": (page.t("body") or "")[:MAX_FILE_CHARS],
        }
    files = []
    for name in ("README.md", "CONTRIBUTING.md"):
        result = _read_file(name)
        if "error" not in result:
            files.append({"path": result["path"], "content": result["content"][:4000]})
    doc_files = []
    for path in _iter_allowlisted():
        rel = path.relative_to(_base()).as_posix()
        if rel.startswith("docs/") and rel.endswith(".md"):
            doc_files.append(rel)
    return {
        "docs_page": docs_page,
        "readme_and_contributing": files,
        "doc_files": doc_files,
        "repo_url": settings.PROJECT_SOURCE_URL,
        "project_author": settings.PROJECT_SOURCE_AUTHOR,
    }


def read_project_file(path: str = ""):
    return _read_file(path)


def search_project_docs(query: str = "", limit: int = 8):
    q = (query or "").strip().lower()
    if not q:
        return {"error": "empty_query", "results": []}
    limit = max(1, min(int(limit or 8), MAX_SEARCH_HITS))
    results = []
    for path in _iter_allowlisted():
        if path.suffix.lower() not in {".md", ".py", ".yml", ".template", ""}:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lower = text.lower()
        idx = lower.find(q)
        if idx == -1:
            continue
        start = max(0, idx - 80)
        snippet = text[start : start + MAX_SNIPPET].replace("\n", " ")
        results.append(
            {
                "path": path.relative_to(_base()).as_posix(),
                "snippet": snippet,
            }
        )
        if len(results) >= limit:
            break
    return {"query": query, "results": results, "count": len(results)}


def project_tools() -> list[Tool]:
    empty = {"type": "object", "properties": {}}
    return [
        Tool(
            "list_capabilities",
            "Summarise what this portfolio site exposes: sections, searchable kinds, "
            "agent limits, provider name (not the API key), and docs/repo links.",
            empty,
            list_capabilities,
            group="project",
        ),
        Tool(
            "list_data_sources",
            "List enabled open-data connectors and remote MCP servers configured for the agent.",
            empty,
            list_data_sources,
            group="project",
        ),
        Tool(
            "list_tools",
            "List the tools currently available to the assistant (names and descriptions).",
            empty,
            list_tools,
            group="project",
        ),
        Tool(
            "get_project_docs",
            "Read the public docs page plus README/CONTRIBUTING excerpts and a list of docs/*.md files.",
            empty,
            get_project_docs,
            group="project",
        ),
        Tool(
            "read_project_file",
            "Read one allowlisted project file (docs, README, curated source). "
            "Refuses paths outside the allowlist (no .env, var/, secrets).",
            {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path from the project root, e.g. docs/configuration.md",
                    }
                },
                "required": ["path"],
            },
            read_project_file,
            group="project",
        ),
        Tool(
            "search_project_docs",
            "Substring search over allowlisted documentation and curated source files.",
            {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 12},
                },
                "required": ["query"],
            },
            search_project_docs,
            group="project",
        ),
    ]
