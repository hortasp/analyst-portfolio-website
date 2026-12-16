# How the site is structured

This portfolio is a **content-driven Django site**: almost everything a visitor sees lives in the database and is edited in the admin. The codebase is the product shell (routing, search, assistant, deploy); your CV and stories are data.

Public URLs are language-prefixed (`/en/…`, `/es/…`). The first visit without a language cookie follows the browser `Accept-Language` header; the header dropdown then sets a cookie.

## Home

The home page is a compact CV-style landing:

1. **Hero** — name, headline, location/availability, short bio, CV download and social links (`Site settings`).
2. **Explore** — top tags and jump links to each visible home section.
3. **Section blocks** — one block per `NavSection` with **show on home** enabled (stories, portfolio, experience, skills, …).
4. **Search dock** — thin fixed search bar at the bottom; live HTMX results open above it.
5. **Assistant bubble** — floating chat when the agent section is visible and the assistant is enabled.

Limits for “how many items on home” live in code (`HOME_LIMITS`); experience is intentionally uncapped so the home timeline can show a full career.

## Sections (nav + home)

Each section is a `NavSection` row. You can rename labels (EN/ES), reorder, hide from the menu, or hide from home without deleting content.

| Key | What visitors see |
| --- | --- |
| **Stories** | Narrative case studies (Markdown + optional deep dive). List + detail pages; searchable. |
| **Portfolio** | Studies with optional PDF/HTML upload, cover, Markdown body, chart/table/resource artifacts. |
| **Experience** | Roles with achievements and tags; detail pages. |
| **Skills / Tools** | Grouped chips with optional levels and short descriptions. |
| **Education / Certifications / Languages** | Compact CV lists (certifications & languages often home-only, not in the main nav). |
| **Assistant** | Full-page chat at `/assistant/` plus the site-wide floating bubble. |
| **Contact** | Rate-limited form (honeypot, time trap, optional Turnstile) → admin inbox + optional email. |
| **Docs** | The published Markdown page with slug `docs` (this site’s self-description). |
| **Footer credit** | Always links to the original open-source shell (`PROJECT_SOURCE_URL` in settings) — not editable in admin. |

Section list/detail templates live under `templates/cv/`, `templates/stories/`, `templates/portfolio/`, etc. Loaders are in `apps/core/sections.py`.

## Search

- Full-text search over published content (SQLite FTS5).
- Filters by kind and tags.
- Home dock and `/search/` share the same backend; only the chrome differs.
- After bulk imports, run `manage.py rebuild_index` (also available from the admin dropdown).

Kinds are registered in `apps/search/registry.py`. New content types must implement `search_document()`, `is_public()`, and `get_absolute_url()`.

## Pages

Free-form Markdown pages (`Page` model). The special slug **`docs`** is served at `/docs/` and linked from the Docs nav item. Other pages can appear in the nav (`show in menu`) at `/p/<slug>/`.

## Theme and chrome

`Theme settings` drives CSS variables (colours, fonts, dark palette, logo, favicon, custom CSS). Public chrome strings (buttons, empty states, agent waiting copy) come from gettext catalogs under `locale/`.

## Artifacts

Stories, studies, pages, and **agent answers** share one block format: Markdown text plus fenced `chart` / `table` / `resources` JSON. See [artifacts.md](artifacts.md). Long resource lists and tables collapse to the first few rows with a “more” control.

## Related guides

- [Admin panel](admin.md) — day-to-day editing
- [AI assistant](agent.md) — tools, routing, safety
- [Configuration](configuration.md) — env vars and models
- [Installation](installation.md) / [Deployment](deployment.md)
