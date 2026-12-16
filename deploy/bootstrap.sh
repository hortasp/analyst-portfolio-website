#!/usr/bin/env bash
# Idempotent first-time provisioning for Ubuntu 22.04/24.04.
# Run as root on a fresh droplet. Fill in DOMAIN and APP_NAME first.
set -euo pipefail

APP_NAME="${APP_NAME:-portfolio}"
DOMAIN="${DOMAIN:?Set DOMAIN=your.domain.tld}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"
REPO_URL="${REPO_URL:?Set REPO_URL=git@github.com:org/repo.git}"
ENV_NAME="${ENV_NAME:-production}"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  nginx certbot python3-certbot-nginx sqlite3 curl ufw fail2ban \
  git ca-certificates build-essential pkg-config libjpeg-dev zlib1g-dev \
  apache2-utils awscli gettext

# uv
if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ln -sf /root/.local/bin/uv /usr/local/bin/uv
fi

id -u "${DEPLOY_USER}" >/dev/null 2>&1 || useradd --system --create-home --shell /bin/bash "${DEPLOY_USER}"
mkdir -p "/opt/${APP_NAME}" "/var/lib/${APP_NAME}/${ENV_NAME}"/{media,cache,static} \
  "/etc/${APP_NAME}" "/var/backups/${APP_NAME}/${ENV_NAME}" /var/www/certbot
chown -R "${DEPLOY_USER}:${DEPLOY_USER}" "/opt/${APP_NAME}" "/var/lib/${APP_NAME}" "/var/backups/${APP_NAME}"

# Limited sudo for restarts
cat >"/etc/sudoers.d/${APP_NAME}" <<EOF
${DEPLOY_USER} ALL=(root) NOPASSWD: /bin/systemctl restart ${APP_NAME}@*, /bin/systemctl reload nginx, /usr/sbin/nginx -s reload, /usr/sbin/nginx -t
EOF
chmod 440 "/etc/sudoers.d/${APP_NAME}"

# Clone bare working copy for deploys
if [[ ! -d "/opt/${APP_NAME}/repo/.git" ]]; then
  sudo -u "${DEPLOY_USER}" git clone "${REPO_URL}" "/opt/${APP_NAME}/repo"
fi

# Env file skeleton (fill secrets manually)
ENV_FILE="/etc/${APP_NAME}/${ENV_NAME}.env"
if [[ ! -f "${ENV_FILE}" ]]; then
  cat >"${ENV_FILE}" <<EOF
DJANGO_SETTINGS_MODULE=config.settings.prod
DJANGO_SECRET_KEY=$(openssl rand -hex 32)
DJANGO_ALLOWED_HOSTS=${DOMAIN}
DJANGO_CSRF_TRUSTED_ORIGINS=https://${DOMAIN}
DATA_DIR=/var/lib/${APP_NAME}/${ENV_NAME}
ADMIN_URL=manage-$(openssl rand -hex 4)/
ADMIN_REQUIRE_OTP=true
SITE_LANGUAGES=en,es
DEFAULT_LANGUAGE=en
TIME_ZONE=Europe/Madrid
DEEPSEEK_API_KEY=
EMAIL_HOST=
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=noreply@${DOMAIN}
RATELIMIT_IP_META_KEY=HTTP_X_FORWARDED_FOR
SITE_NOINDEX=false
EOF
  chmod 640 "${ENV_FILE}"
  chown root:"${DEPLOY_USER}" "${ENV_FILE}"
  echo "Created ${ENV_FILE} — edit secrets before first deploy."
fi

# systemd unit
UNIT_SRC="$(dirname "$0")/systemd/app@.service.template"
UNIT_DST="/etc/systemd/system/${APP_NAME}@.service"
sed "s/\${APP_NAME}/${APP_NAME}/g" "${UNIT_SRC}" >"${UNIT_DST}"
systemctl daemon-reload

# nginx template
NGINX_SRC="$(dirname "$0")/nginx/site.conf.template"
export APP_PORT=8000
export STATIC_ROOT="/var/lib/${APP_NAME}/${ENV_NAME}/static"
export MEDIA_ROOT="/var/lib/${APP_NAME}/${ENV_NAME}/media"
envsubst '${DOMAIN} ${APP_NAME} ${APP_PORT} ${STATIC_ROOT} ${MEDIA_ROOT}' \
  <"${NGINX_SRC}" >"/etc/nginx/sites-available/${APP_NAME}"
ln -sfn "/etc/nginx/sites-available/${APP_NAME}" "/etc/nginx/sites-enabled/${APP_NAME}"
rm -f /etc/nginx/sites-enabled/default
nginx -t

ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable

systemctl enable --now fail2ban
certbot --nginx -d "${DOMAIN}" --non-interactive --agree-tos -m "admin@${DOMAIN}" || true
systemctl reload nginx

# Nightly backup timer
cat >"/etc/systemd/system/${APP_NAME}-backup.service" <<EOF
[Unit]
Description=Backup ${APP_NAME} database and media
[Service]
Type=oneshot
Environment=APP_NAME=${APP_NAME}
Environment=ENV_NAME=${ENV_NAME}
Environment=DATA_DIR=/var/lib/${APP_NAME}/${ENV_NAME}
ExecStart=/opt/${APP_NAME}/current/deploy/backup.sh
User=${DEPLOY_USER}
EOF
cat >"/etc/systemd/system/${APP_NAME}-backup.timer" <<EOF
[Unit]
Description=Nightly ${APP_NAME} backup
[Timer]
OnCalendar=*-*-* 03:15:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now "${APP_NAME}-backup.timer"

echo "Bootstrap done. Next: configure GitHub deploy secrets and push to main."
