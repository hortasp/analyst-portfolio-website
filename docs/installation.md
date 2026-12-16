# Installation

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- SQLite (bundled with Python)

## Development

```bash
git clone <repo-url> analyst-portfolio-website
cd analyst-portfolio-website
cp .env.example .env
# Set DJANGO_SECRET_KEY to any long random string for local work
uv sync --group dev
uv run python manage.py migrate
uv run python manage.py compilemessages
uv run python manage.py load_demo
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

`compilemessages` builds the EN/ES UI catalogs under `locale/` (needs `gettext` / `msgfmt` on the machine).

Open http://127.0.0.1:8000/ and http://127.0.0.1:8000/admin/.

Optional two-factor login for the admin:

```bash
uv run python manage.py create_totp_device <username>
```

Then set `ADMIN_REQUIRE_OTP=true` in `.env`.

## Edit content after seeding

`load_demo` loads the packaged persona once. From then on, prefer the **Django admin** for Site settings, theme, CV, stories and studies.

Optional bulk helpers (not required for day-to-day use):

```bash
uv run python manage.py import_jsonresume path/to/resume.en.json --language en --as-tools
uv run python manage.py import_jsonresume path/to/resume.es.json --language es --no-site
```

3. Import Markdown stories/studies with an **Import profile** created in the admin:

```bash
uv run python manage.py import_markdown ./content --profile my-stories --dry-run
uv run python manage.py import_markdown ./content --profile my-stories
```

4. Rebuild search after bulk imports:

```bash
uv run python manage.py rebuild_index
```

## Production (DigitalOcean droplet)

See [deployment.md](deployment.md).
