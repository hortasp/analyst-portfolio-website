This site is not only a CV — it is a **reusable product**: a bilingual portfolio shell with search, structured content, Markdown artifacts, and a tool-calling AI assistant grounded in the same database you are browsing.

The public experience and the admin CMS are designed together. What you read here is the short tour; {repo_blurb}

## What you are looking at

### Home as a living CV

The landing page is intentionally compact: identity and bio first, then jump links and tags, then section blocks (stories, portfolio, experience, skills, tools, education, …). A **thin search dock** stays at the bottom so you can query the whole corpus without leaving home. When the assistant is enabled, a **floating chat** sits beside that dock.

### Sections with a job each

| Area | Role |
| --- | --- |
| **Stories** | Narrative case studies — what happened, why it mattered, optional deep dive. |
| **Portfolio** | Studies that can ship PDF/HTML uploads plus Markdown with live **charts, tables, and resource lists**. |
| **Experience / skills / tools / education** | Classic CV structure, bilingual, taggable, searchable. |
| **Contact** | Hardened form (rate limits, honeypot, optional captcha) into a private inbox. |
| **Docs** | This page — the project explaining itself. |
| **Assistant** | Full-page chat at `/assistant/` plus the site-wide bubble. |

Sections can be renamed, reordered, or hidden from the menu or home without deleting content — that is all admin configuration.

### Search and tags

Full-text search (SQLite FTS) covers published items. Filter by type or follow tags from home, stories, and studies. Results stay fast enough for live typing on the home dock.

### Bilingual by design

URLs are prefixed (`/en/`, `/es/`). First visit follows your browser language; the header dropdown remembers your choice. Content translations are edited per language in the admin; chrome strings (buttons, empty states) come from gettext catalogs.

## How content is managed

Day-to-day editing happens in the **Django admin** (Unfold UI, optional one-time passwords):

- **Site settings** — name, bio, CV PDF, SEO, private contact email, repository link.
- **Theme** — colours, fonts, dark palette, logo — exposed as CSS variables on every page.
- **CV & narrative models** — skills, tools, experience, stories, studies, pages, tags.
- **Publish flags** — draft vs public; search and the assistant only see published items.

There is a one-shot seed (`load_demo`) for fresh installs. After that, the database is the source of truth — no external CMS at runtime.

## How the AI assistant works

The assistant is an **OpenAI-compatible tool-calling agent**, not an unconstrained web chatbot.

1. Your question is rate-limited and stored in a session conversation.
2. The model receives a system prompt built from admin templates (persona, sections, language, enabled data sources, routing playbook).
3. It may call **real tools** in a loop: search/read portfolio content, query enabled open-data connectors (for example CIS, INE, datos.gob.es, or a remote MCP), or read allowlisted project docs/source to explain how this software works.
4. Each tool call is logged and shown under the answer as a chip (so you can see what it actually used).
5. The final answer is structured **blocks** — Markdown, resource cards, charts, tables — the same artifact format used in portfolio studies. Long lists collapse behind a “more” control.

Routing instructions in the admin are the behavioural “skill”: when to navigate vs deep-read vs run a multi-step data hunt vs explain the product. API keys stay in the server environment; the database only stores the env var *name*.

## Why this is a portfolio piece

- **One stack you can host**: Django, SQLite, HTMX, nginx/systemd templates, CI → staging/production.
- **Content and product in one place**: the same artifacts and search index feed both humans and the agent.
- **Honest grounding**: the model is steered to cite portfolio items and open-data sources instead of inventing a career.
- **Reusable**: swap the seed persona, theme, and copy — keep the shell.

If you are evaluating the engineering, start from the repository docs (`docs/overview.md`, `docs/admin.md`, `docs/agent.md`) or the always-on source credit in the footer. If you are evaluating the analyst, use **Stories**, **Portfolio**, and the assistant on this site.
