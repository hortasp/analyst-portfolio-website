# Deployment

Templates live in `deploy/`. They contain **placeholders only** — never commit rendered configs with your domain or secrets.

The layout is designed to **coexist with other sites on the same Ubuntu droplet**: each environment gets its own hostname, data directory, gunicorn unix socket, and `current-*` symlink. Bootstrap does **not** force-enable UFW or remove other nginx sites.

## Layout on the server

```text
/opt/portfolio/
  repo/                    # git mirror for deploy.sh
  releases/<sha>/          # unpacked releases (shared by SHA)
  current-production → …
  current-staging → …
/var/lib/portfolio/production/   # DB, media, static, cache
/var/lib/portfolio/staging/
/etc/portfolio/production.env
/etc/portfolio/staging.env
/etc/nginx/sites-enabled/portfolio-production
/etc/nginx/sites-enabled/portfolio-staging
/run/portfolio-production/gunicorn.sock
/run/portfolio-staging/gunicorn.sock
```

Systemd instances: `portfolio@production`, `portfolio@staging`.

## Shared droplet: first-time setup

Pick **two hostnames** that are not already used by other vhosts (check with `sudo nginx -T | grep server_name`).

1. Point DNS A/AAAA for both hosts at the droplet.
2. Clone the repo somewhere (HTTPS is fine for a public repo):

```bash
git clone https://github.com/hortasp/analyst-portfolio-website.git
cd analyst-portfolio-website
```

3. As **root**:

```bash
sudo -i
export APP_NAME=portfolio
export DOMAIN=portfolio.example.com                 # production hostname
export STAGING_DOMAIN=portfolio-staging.example.com # optional but recommended
export REPO_URL=https://github.com/hortasp/analyst-portfolio-website.git
# Do NOT set MANAGE_UFW=1 on a shared box unless you intend to reconfigure UFW.
bash /home/pedro/analyst-portfolio-website/deploy/bootstrap.sh
```

Or install one environment at a time:

```bash
export APP_NAME=portfolio REPO_URL=https://github.com/hortasp/analyst-portfolio-website.git
export DOMAIN=portfolio.example.com ENV_NAME=production
bash deploy/install-env.sh

export DOMAIN=portfolio-staging.example.com ENV_NAME=staging
bash deploy/install-env.sh
```

4. Edit secrets:

```bash
nano /etc/portfolio/production.env
nano /etc/portfolio/staging.env   # SITE_NOINDEX should already be true
```

Save each file’s `ADMIN_URL`.

5. Deploy code + start services:

`portfolio@*` will fail until the first deploy creates `/opt/portfolio/current-*`.  
`uv` must be on the system PATH (`/usr/local/bin/uv`); bootstrap links it there.  
Read the SHA as `deploy` (or mark the repo safe) so it is not empty:

```bash
sudo git config --system --add safe.directory /opt/portfolio/repo
SHA=$(sudo -u deploy git -C /opt/portfolio/repo rev-parse HEAD)
echo "Deploying $SHA"

sudo -u deploy env APP_NAME=portfolio \
  HEALTH_URL=https://portfolio.example.com/healthz \
  /opt/portfolio/repo/deploy/deploy.sh production "$SHA"
sudo systemctl enable --now portfolio@production

sudo -u deploy env APP_NAME=portfolio \
  HEALTH_URL=https://portfolio-staging.example.com/healthz \
  /opt/portfolio/repo/deploy/deploy.sh staging "$SHA"
sudo systemctl enable --now portfolio@staging
```

6. Seed **each** environment once (separate databases):

```bash
cd /opt/portfolio/current-production
set -a; source /etc/portfolio/production.env; set +a
.venv/bin/python manage.py load_demo
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py create_totp_device <username>

cd /opt/portfolio/current-staging
set -a; source /etc/portfolio/staging.env; set +a
.venv/bin/python manage.py load_demo
.venv/bin/python manage.py createsuperuser
```

### Staging: basic auth + Django DEBUG

Staging is meant to be private:

1. **Nginx HTTP basic auth** (`.htaccess`-style) via `staging.conf.template` and `/etc/portfolio/staging.htpasswd`.  
   Password is printed the first time `install-env.sh` runs for staging (or set `HTPASSWD_USER` / `HTPASSWD_PASS`).  
   Reset later: `sudo htpasswd /etc/portfolio/staging.htpasswd staging`  
   `/healthz` is exempt so deploy health checks still work without credentials.
2. **`DJANGO_SETTINGS_MODULE=config.settings.staging`** → `DEBUG=True` and `SITE_NOINDEX=true`, still behind TLS + basic auth.  
   Production keeps `config.settings.prod` with `DEBUG=False`.

If staging was bootstrapped before this existed, on the droplet:

```bash
# Point Django at staging settings
sudo sed -i 's|^DJANGO_SETTINGS_MODULE=.*|DJANGO_SETTINGS_MODULE=config.settings.staging|' /etc/portfolio/staging.env

# Refresh nginx (basic auth) + htpasswd after pulling this commit into /opt/portfolio/repo
sudo -i
export DOMAIN=portfolio-staging.example.com ENV_NAME=staging APP_NAME=portfolio
# optional: HTPASSWD_USER=staging HTPASSWD_PASS='your-password'
bash /opt/portfolio/repo/deploy/install-env.sh
```

Then redeploy staging and `systemctl restart portfolio@staging`.

## What the scripts do

| File | Role |
| --- | --- |
| `bootstrap.sh` | Install packages; call `install-env` for production (+ staging if `STAGING_DOMAIN` set). Shared-host safe (no UFW force, no deleting other sites). |
| `install-env.sh` | One env: dirs, env file, systemd unit, nginx vhost for **that hostname only**, certbot, backup timer. |
| `nginx/site.http.conf.template` | HTTP-only vhost until certificates exist. |
| `nginx/site.conf.template` | Production TLS vhost. |
| `nginx/staging.conf.template` | Staging TLS + basic auth + `noindex`. |
| `systemd/app@.service.template` | Per-instance working dir + socket (`current-%i`, `portfolio-%i`). |
| `deploy.sh` | Release → migrate → compilemessages → collectstatic → `current-$ENV` → restart → health check. |
| `backup.sh` | SQLite `.backup` + media tarball. |

## GitHub Actions

Same as before: Environment secrets for SSH, plus:

| Variable | Example |
| --- | --- |
| `PRODUCTION_HEALTH_URL` | `https://portfolio.example.com/healthz` |
| `STAGING_HEALTH_URL` | `https://portfolio-staging.example.com/healthz` |
| `STAGING_ENABLED` | `true` when staging is ready |
| `APP_NAME` | `portfolio` |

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
