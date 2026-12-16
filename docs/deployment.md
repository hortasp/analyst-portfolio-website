# Deployment

Templates live in `deploy/`. They contain **placeholders only** — never commit rendered configs with your domain or secrets.

## First-time bootstrap

On a fresh Ubuntu droplet, as root:

```bash
export APP_NAME=portfolio
export DOMAIN=example.com
export REPO_URL=git@github.com:pedrocarrerahortas/analyst-portfolio-website.git
export ENV_NAME=production
bash deploy/bootstrap.sh
```

Then:

1. Edit `/etc/portfolio/production.env` (API keys, SMTP, admin URL).
2. Add the droplet’s deploy key to GitHub and set Environment secrets (`SSH_HOST`, `SSH_USER`, `SSH_PRIVATE_KEY`, `SSH_FINGERPRINT`).
3. Push to `main` (or run the production deploy workflow manually).

## What the templates do

| File | Role |
| --- | --- |
| `nginx/site.conf.template` | TLS, static/media, rate limits, HTML CSP sandbox |
| `nginx/staging.conf.template` | Same + basic auth + `noindex` |
| `systemd/app@.service.template` | Gunicorn unit per environment |
| `deploy.sh` | Backup → sync → migrate → compilemessages → collectstatic → restart → health check → rollback |
| `backup.sh` | SQLite `.backup` + media tarball, optional Spaces upload |

## Staging on the same droplet

Create `/etc/portfolio/staging.env` with its own `DATA_DIR`, set `SITE_NOINDEX=true`, render `staging.conf.template`, and set repository variable `STAGING_ENABLED=true`.

## What must never be public

- `.env` / `/etc/<app>/*.env`
- SSH keys, droplet IPs in the repo
- `db.sqlite3`, `media/`, backups, conversation logs
- Personal CV / interview content
- Rendered nginx configs (commit only `*.template`)
