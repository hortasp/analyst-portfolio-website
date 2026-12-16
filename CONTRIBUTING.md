# Contributing

## Setup

Follow [docs/installation.md](docs/installation.md). Install pre-commit hooks:

```bash
uv run pre-commit install
```

## Checks

```bash
uv run ruff check .
uv run ruff format .
uv run pytest
uv run python manage.py makemigrations --check --dry-run
```

## Guidelines

- Keep personal / deployment-specific data out of the repository. Content belongs in the database; secrets belong in environment variables.
- Prefer Django templates + HTMX over a separate JS build.
- New searchable content types must register in `apps/search/registry.py` and implement `search_document()`, `is_public()`, and `get_absolute_url()`.
- Agent tools must only return published content and must cite sources for open data.
- Product behaviour belongs in [docs/](docs/) (especially [overview](docs/overview.md), [admin](docs/admin.md), [agent](docs/agent.md)). Keep the public `/docs/` seed (`apps/core/seed/docs_*.md`) visitor-facing; keep `docs/*.md` the engineering handbook.

## Pull requests

Open PRs against `develop`. Releases to production go `develop` → `main`.
