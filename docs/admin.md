# Admin panel

The admin is the **primary CMS** for this site. After `load_demo`, you should not need to edit JSON or Markdown files on disk for day-to-day content — use the Unfold-styled Django admin (OTP optional/required via env).

Default path is `/admin/` locally; in production set a non-guessable `ADMIN_URL` (bootstrap generates something like `manage-a1b2c3d4/`).

## Access and security

1. `createsuperuser` once per environment.
2. With `ADMIN_REQUIRE_OTP=true`, enroll a TOTP device (`manage.py create_totp_device <username>`) and keep a backup code offline.

### Splash / maintenance page

In **Site settings → Splash page**, enable the splash and set a short message per language (language tabs). While enabled, public pages show only that message (admin, `/healthz`, and static files stay available).
3. Prefer a long random admin path, HTTPS-only cookies (production settings), and never commit `.env`.

## Language tabs (django-parler)

Translatable models show **language tabs** (EN / ES by default). Save each language explicitly when you change translated fields (title, body, bio, …). Non-translated fields (dates, URLs, publish flags, order) are shared.

UI chrome (“Search”, “Contactar”, …) is **not** edited here — it lives in gettext (`locale/`). Content and section labels are parler.

## What to edit where

### Identity and chrome

| Admin model | Use for |
| --- | --- |
| **Site settings** | Owner name, avatar, headline, bio, location, availability, CV PDF, SEO description, footer text, **contact email** (private inbox), analytics snippet, OG image. The footer source-code credit is fixed in settings (not editable here). |
| **Theme** | Primary/accent/surface colours, fonts, dark palette, logo, favicon, custom CSS, default light/dark/auto mode |
| **Sections** | Labels, order, visible, show in menu, show on home, optional intro |
| **Social links** | Header/hero buttons (LinkedIn, GitHub, …) |
| **Pages** | Free Markdown pages; keep slug `docs` for `/docs/` |
| **Tags** | Shared taxonomy for stories, studies, experience, … |

### CV content

| Model | Notes |
| --- | --- |
| **Skills / Tools** | Category groups chips on home and section pages |
| **Experience** | Roles + nested **achievements**; tags; optional detail description |
| **Education / Certifications / Spoken languages** | Standard CV lists |

Publish flags control public visibility and search indexing.

### Narrative content

| Model | Notes |
| --- | --- |
| **Stories** | Public narrative; optional collapsed **deep dive**; Markdown + artifacts |
| **Studies** (Portfolio) | Upload PDF or self-contained HTML, cover image, Markdown body with charts/tables/resources |

### Assistant

| Model | Notes |
| --- | --- |
| **Agent configuration** | Enable flag, provider preset, model, system prompt, **routing instructions**, persona/welcome/examples (translated), temperature, tool iterations, history length, rate limit, daily token budget |
| **Data sources** | Toggle CIS / INE / datos.gob.es or add a remote MCP server |
| **Conversations / messages** | Debug past chats and **tool call** logs (name, args preview, duration, errors) |

See [agent.md](agent.md) for behaviour. The API key itself is never stored in the DB — only the **environment variable name**.

### Inbox and imports

| Model | Notes |
| --- | --- |
| **Contact messages** | Every submission is stored here even if SMTP fails |
| **Import profiles / section rules** | Optional bulk Markdown import (`import_markdown`); not required for normal editing |

### Admin shortcuts

The Unfold sidebar / site dropdown can include **View site** and **Rebuild search index**. Use rebuild after large imports or if search looks stale.

## Typical workflows

**Update a story (both languages)**  
Stories → open item → edit EN → save → switch to ES → edit → save → confirm it appears on `/es/stories/…`.

**Retheme**  
Theme → set primary/accent/fonts → save → hard-refresh the public site (CSS variables are inlined from the DB).

**Turn the assistant on**  
Set `DEEPSEEK_API_KEY` (or your chosen env) on the server → Agent configuration → provider preset → enable → check “API key” status line → enable data sources you want → smoke-test the bubble.

**Contact inbox**  
Site settings → `contact_email` → SMTP env vars → optional Turnstile keys → send a test from `/contact/`.

## What not to do in admin

- Do not paste secrets into Site settings or Theme custom CSS.
- Do not rely on draft content being private unless **published** is off (and you understand search/agent only see published items).
- Do not expect changing model **field defaults** in code to rewrite existing singleton rows — edit Theme / Agent config explicitly (or re-run `load_demo` on a disposable DB).
