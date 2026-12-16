# Analyst Portfolio Website

A reusable, self-hosted **portfolio product** for analysts — bilingual CV and case studies, full-text search, Markdown artifacts (charts / tables / resources), and a tool-calling AI assistant grounded in the same published content.

**Repository:** [`pedrocarrerahortas/analyst-portfolio-website`](https://github.com/pedrocarrerahortas/analyst-portfolio-website)

- Navigable CV (skills, tools, experience, education, stories)
- Portfolio studies (PDF / HTML / Markdown) with shared artifact blocks
- Live search (home dock + full search page) and tags
- AI assistant on any OpenAI-compatible API (DeepSeek by default), with pluggable open-data connectors (CIS, INE, datos.gob.es, remote MCP) and allowlisted project-meta tools
- Content seeded once, then edited in the Django admin
- SQLite + Django templates + HTMX; nginx / systemd / DigitalOcean deploy templates

This repository is meant to be shown as engineering work as well as a CV host: the running site’s **/docs/** page explains the product to visitors; the guides below are the full handbook.

## Quick start

```bash
cp .env.example .env
# Set DJANGO_SECRET_KEY to a long random string
uv sync --group dev
uv run python manage.py migrate
uv run python manage.py compilemessages
uv run python manage.py load_demo
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Open http://127.0.0.1:8000/ — you should see the seeded portfolio. Change anything afterwards in the admin (no external content library at runtime).

`compilemessages` needs `gettext` / `msgfmt` on the machine (also run on deploy).

## Documentation

**Understand the product**

- [How the site is structured](docs/overview.md)
- [Admin panel](docs/admin.md)
- [AI assistant](docs/agent.md)
- [Docs index](docs/README.md)

**Run and ship**

- [Installation](docs/installation.md)
- [Configuration](docs/configuration.md)
- [Deployment](docs/deployment.md)
- [Branching & CI](docs/branching.md)

**Extend**

- [Artifact blocks](docs/artifacts.md)
- [Adding a data connector](docs/adding-a-connector.md)

## Licence

MIT — see [LICENSE](LICENSE).
