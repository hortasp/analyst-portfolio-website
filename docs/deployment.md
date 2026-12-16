# Deployment

Templates live in `deploy/`. They contain **placeholders only** — never commit rendered configs with your domain or secrets.

<!-- deploy-verify: touch to confirm staging CI → droplet -->

The layout **coexists with other sites** on the same Ubuntu droplet: each environment gets its own hostname, data directory, gunicorn unix socket, and `current-*` symlink. Bootstrap does **not** force-enable UFW or remove other nginx sites.

## Who runs what

| Who | Does |
| --- | --- |
| **root** (once) | `bootstrap.sh` / `install-env.sh` — packages, nginx, certs, env files, systemd |
| **your sudo login** | `portfolio-setup` (first time) / `portfolio-release` (later) |
| **deploy** | Owns `/opt/portfolio`, runs gunicorn; GitHub Actions SSHes as this user |

## Layout on the server

```text
/opt/portfolio/
  bin/portfolio-release    # sudo one-liner (later deploys)
  bin/portfolio-setup      # first time: release + seed + admin + OTP
  repo/                    # git mirror
  releases/<sha>/
  current-production → …
  current-staging → …
/var/lib/portfolio/production/   # DB, media, static, cache
/var/lib/portfolio/staging/
/etc/portfolio/production.env
/etc/portfolio/staging.env
/etc/nginx/sites-enabled/portfolio-production
/etc/nginx/sites-enabled/portfolio-staging
```

Systemd: `portfolio@production`, `portfolio@staging`.

## 1. First-time setup (root, once)

Pick two hostnames not already used (`sudo nginx -T | grep server_name`). Point DNS at the droplet, then:

```bash
sudo -i
export APP_NAME=portfolio
export DOMAIN=portfolio.example.com
export STAGING_DOMAIN=portfolio-staging.example.com
export REPO_URL=https://github.com/hortasp/analyst-portfolio-website.git
# Do NOT set MANAGE_UFW=1 on a shared box.
bash /path/to/repo/deploy/bootstrap.sh
```

Or install one environment at a time with `deploy/install-env.sh`.

## 2. Edit secrets

```bash
sudo nano /etc/portfolio/production.env
sudo nano /etc/portfolio/staging.env
```

Check especially:

- `DJANGO_ALLOWED_HOSTS` / `DJANGO_CSRF_TRUSTED_ORIGINS` (must match the real hostname)
- `DJANGO_SETTINGS_MODULE` — staging must be `config.settings.staging`
- API keys, email, `ADMIN_URL`

## 3. First-time setup (per environment)

One command does release + seed + superuser + OTP QR:

```bash
sudo /opt/portfolio/bin/portfolio-setup production
sudo /opt/portfolio/bin/portfolio-setup staging
# or: sudo portfolio-setup production
```

It will:

1. Run a release if `current-*` is missing (migrate, compilemessages, collectstatic, restart)
2. `load_demo` if the DB has no content yet
3. `createsuperuser` (interactive prompts, or set `ADMIN_USERNAME` / `ADMIN_PASSWORD` / `ADMIN_EMAIL`)
4. `create_totp_device` and print the authenticator QR

Non-interactive example:

```bash
ADMIN_USERNAME=admin ADMIN_PASSWORD='…' ADMIN_EMAIL=you@example.com \
  sudo -E portfolio-setup staging
```

Recreate OTP later: `REPLACE_OTP=1 ADMIN_USERNAME=admin sudo -E portfolio-setup staging`

Django shell / any other management command:

```bash
sudo -u deploy bash -lc '
  cd /opt/portfolio/current-staging
  set -a; source /etc/portfolio/staging.env; set +a
  .venv/bin/python manage.py shell
'
```

## 4. Ongoing deploys

**Preferred:** push to `develop` (staging) or merge to `main` (production). GitHub Actions SSHes as `deploy` and runs `deploy.sh` (migrate, messages, static, restart).

**Manual:**

```bash
sudo portfolio-release staging
sudo portfolio-release production
```

Pull latest into the mirror first if needed:

```bash
sudo -u deploy git -C /opt/portfolio/repo fetch origin
sudo -u deploy git -C /opt/portfolio/repo checkout main   # or develop
sudo -u deploy git -C /opt/portfolio/repo pull --ff-only
sudo portfolio-release production
```

### Staging: basic auth + Django DEBUG

1. Nginx HTTP basic auth via `staging.conf.template` and `/etc/portfolio/staging.htpasswd` (password printed on first `install-env`). Reset: `sudo htpasswd /etc/portfolio/staging.htpasswd staging`. `/healthz` is exempt for deploy probes.
2. `DJANGO_SETTINGS_MODULE=config.settings.staging` → `DEBUG=True`, `SITE_NOINDEX=true`.

## What the scripts do

| File | Role |
| --- | --- |
| `bootstrap.sh` | Packages + `install-env` for production (+ staging if `STAGING_DOMAIN` set) |
| `install-env.sh` | One env: dirs, env file, systemd, nginx, certbot, backup timer, installs `portfolio-release` |
| `portfolio-release` | Root wrapper: resolve SHA, run deploy as `deploy` user |
| `portfolio-setup` | First time: release (if needed) + load_demo + createsuperuser + OTP QR |
| `deploy.sh` | Release → migrate → compilemessages → collectstatic → symlink → restart → health check |
| `nginx/*.template` | Production TLS / staging TLS+auth / HTTP until certs |
| `systemd/app@.service.template` | Per-instance `current-%i` + socket |
| `backup.sh` | SQLite + media backup |

## GitHub Actions

Environment secrets (`staging` / `production`):

| Secret | Meaning |
| --- | --- |
| `SSH_HOST` | Droplet hostname or IP |
| `SSH_USER` | **`deploy`** |
| `SSH_PRIVATE_KEY` | Deploy user’s private key |
| `SSH_FINGERPRINT` | Host key fingerprint |

Repository variables:

| Variable | Example |
| --- | --- |
| `PRODUCTION_HEALTH_URL` | `https://portfolio.example.com/healthz` |
| `STAGING_HEALTH_URL` | `https://portfolio-staging.example.com/healthz` |
| `STAGING_ENABLED` | Set `false` to pause staging deploys (otherwise they run) |
| `APP_NAME` | `portfolio` |

See also [branching.md](branching.md).

## Dedicated empty droplet

Only if this machine has no other sites and you want the script to manage the firewall:

```bash
export MANAGE_UFW=1
bash deploy/bootstrap.sh
```

## What must never be public

- `.env` / `/etc/<app>/*.env` / htpasswd files
- SSH keys, droplet IPs in the repo
- `db.sqlite3`, `media/`, backups, conversation logs
- Rendered nginx configs (commit only `*.template`)
