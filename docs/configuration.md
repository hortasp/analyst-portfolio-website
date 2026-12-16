# Configuration

Everything personal is either an environment variable or a Django model.

## Environment variables

See [`.env.example`](../.env.example). Important ones:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required in production (≥ 40 characters) |
| `ADMIN_URL` | Non-default admin path |
| `ADMIN_REQUIRE_OTP` | Require TOTP for admin login |
| `SITE_LANGUAGES` | Comma-separated language codes (`en,es`) |
| `DEFAULT_LANGUAGE` | Fallback language code when `Accept-Language` does not match (also parler default) |
| `DEEPSEEK_API_KEY` | Default DeepSeek preset (`AgentConfig.api_key_env`) |
| `OPENAI_API_KEY` | OpenAI preset |
| *(custom)* | Any env name you set under **Custom** provider |
| `EMAIL_*` / `DEFAULT_FROM_EMAIL` | SMTP so contact form can email you |
| `TURNSTILE_SITE_KEY` / `TURNSTILE_SECRET_KEY` | Cloudflare Turnstile on the contact form |
| `DATA_DIR` | Database, media, cache, collected static files |

## Project attribution

The footer always shows a small credit linking to the original open-source shell. That URL and author name are constants in `config/settings/base.py` (`PROJECT_SOURCE_URL`, `PROJECT_SOURCE_AUTHOR`) — not environment variables and not Site settings — so a fork cannot turn the credit off from the admin.

## Languages (EN / ES)

- Public URLs are prefixed (`/en/…`, `/es/…`) via `i18n_patterns`.
- On a **first visit** with no language cookie, Django’s `LocaleMiddleware` picks the language from the browser `Accept-Language` header (then falls back to `DEFAULT_LANGUAGE`).
- The header **language dropdown** posts to Django’s `set_language` view and sets the `django_language` cookie (kept for one year), so the choice sticks on later visits.
- UI chrome strings live in `locale/*/LC_MESSAGES/`; content translations are edited per language in the admin (django-parler).

## Admin models

Day-to-day editing is documented in [admin.md](admin.md). Short map:

| Model | What it controls |
| --- | --- |
| Site settings | Name, bio, contact email (not shown publicly), SEO |
| Theme | Colours, fonts, logo, favicon, custom CSS |
| Sections | Rename, hide, reorder home/nav sections |
| Pages | Free Markdown pages (`docs` → `/docs/`) |
| Skills / Tools / Experience / … | CV content |
| Stories / Studies | Narrative content and portfolio uploads |
| Agent configuration | Provider URL, model, prompt templates, limits, budget |
| Data sources | Enable CIS / INE / datos.gob.es or add a remote MCP server |
| Import profiles | Rules for `import_markdown` |

Site structure for visitors: [overview.md](overview.md).

## Agent

Full behaviour (tools, routing skills, safety): [agent.md](agent.md). Quick enable checklist:

1. Set the API key in the server environment (`DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, or your custom name).
2. In **Agent configuration**, pick a **provider preset** (DeepSeek / OpenAI / Custom). Presets fill base URL, model, and env var name; Custom leaves those editable for any OpenAI-compatible API.
3. Enable the assistant and confirm the env var is present (admin shows key status).
4. Enable the data sources you want (CIS / INE / datos.gob.es / remote MCP).
5. Default rate limit is `20/h` per IP (editable). Daily token budget is a second kill-switch.
6. The floating chat bubble appears site-wide when the agent is enabled; `/assistant/` remains the full-page chat.
7. Project-meta tools let the model answer questions about this codebase (docs + allowlisted source only — never `.env` / `var/`).
8. Expand **routing instructions** in admin to teach multi-step open-data analysis — that field is the behavioural skill.

## Contact form inbox

1. In **Site settings**, set `contact_email` (private; not shown on the site).
2. Configure SMTP in the environment (`EMAIL_HOST`, credentials, `DEFAULT_FROM_EMAIL`).
3. Optionally enable Turnstile with both `TURNSTILE_*` keys from the [Cloudflare dashboard](https://dash.cloudflare.com/?to=/:account/turnstile). If keys are empty, the form still works with honeypot + time-trap + rate limit only.

Messages are always stored under **Contact messages** in the admin, even if email delivery fails.

## Seeding content

- Fresh installs and CI use `manage.py load_demo`, which loads the packaged persona in [`apps/core/seed/persona.json`](../apps/core/seed/persona.json).
- After that, edit CV, stories, studies, theme, and agent settings in the **Django admin**. Runtime does not depend on any external content library.
- To replace the packaged seed entirely, update `persona.json` (or flush and re-enter content in admin) and commit the result if you want others to get the same bootstrap.

## Artifact blocks

In study Markdown (and in agent answers) you can embed:

````markdown
```chart
{"chart_type":"bar","title":"Example","x":["A","B"],"series":[{"name":"n","data":[1,2]}],"source":"Demo"}
```

```resources
[{"kind":"story","slug":"metrics-framework"}]
```
````

Resources are resolved against the database; invented slugs are dropped.
