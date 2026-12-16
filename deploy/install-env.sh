#!/usr/bin/env bash
# Add or refresh one environment (production|staging) on a shared host.
# Does not touch other nginx sites, UFW, or unrelated systemd units.
#
# Usage (as root):
#   APP_NAME=portfolio DOMAIN=portfolio.example.com ENV_NAME=production \
#     bash deploy/install-env.sh
#   APP_NAME=portfolio DOMAIN=portfolio-staging.example.com ENV_NAME=staging \
#     HTPASSWD_USER=stage HTPASSWD_PASS=secret bash deploy/install-env.sh
#
# Optional:
#   REPO_URL=https://github.com/hortasp/analyst-portfolio-website.git
#   DEPLOY_USER=deploy
#   SKIP_CERTBOT=1          # only write HTTP vhost
#   CERTBOT_EMAIL=you@example.com
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root (sudo -i)." >&2
  exit 1
fi

APP_NAME="${APP_NAME:-portfolio}"
DOMAIN="${DOMAIN:?Set DOMAIN=hostname for this environment only}"
ENV_NAME="${ENV_NAME:?Set ENV_NAME=production or staging}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"
REPO_URL="${REPO_URL:-}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SITE_ID="${APP_NAME}-${ENV_NAME}"
STATIC_ROOT="/var/lib/${APP_NAME}/${ENV_NAME}/static"
MEDIA_ROOT="/var/lib/${APP_NAME}/${ENV_NAME}/media"
ENV_FILE="/etc/${APP_NAME}/${ENV_NAME}.env"
NGINX_AVAILABLE="/etc/nginx/sites-available/${SITE_ID}"
NGINX_ENABLED="/etc/nginx/sites-enabled/${SITE_ID}"
HTPASSWD_FILE="/etc/${APP_NAME}/${ENV_NAME}.htpasswd"
SITE_NOINDEX="false"
DJANGO_SETTINGS="config.settings.prod"
NGINX_TEMPLATE="${SCRIPT_DIR}/nginx/site.conf.template"

if [[ "${ENV_NAME}" == "staging" ]]; then
  SITE_NOINDEX="true"
  DJANGO_SETTINGS="config.settings.staging"
  NGINX_TEMPLATE="${SCRIPT_DIR}/nginx/staging.conf.template"
fi

# Prefer HTTP template until certificates exist (nginx -t must succeed).
if [[ ! -f "/etc/letsencrypt/live/${DOMAIN}/fullchain.pem" ]]; then
  NGINX_TEMPLATE="${SCRIPT_DIR}/nginx/site.http.conf.template"
  echo "No TLS cert for ${DOMAIN} yet — installing HTTP vhost. Run certbot after DNS works."
fi

id -u "${DEPLOY_USER}" >/dev/null 2>&1 || useradd --system --create-home --shell /bin/bash "${DEPLOY_USER}"

mkdir -p "/opt/${APP_NAME}" "/var/lib/${APP_NAME}/${ENV_NAME}"/{media,cache,static} \
  "/etc/${APP_NAME}" "/var/backups/${APP_NAME}/${ENV_NAME}" /var/www/certbot
chown -R "${DEPLOY_USER}:${DEPLOY_USER}" "/opt/${APP_NAME}" "/var/lib/${APP_NAME}" "/var/backups/${APP_NAME}"

# sudoers for this app only
cat >"/etc/sudoers.d/${APP_NAME}" <<EOF
${DEPLOY_USER} ALL=(root) NOPASSWD: /bin/systemctl restart ${APP_NAME}@*, /bin/systemctl reload nginx, /usr/sbin/nginx -s reload, /usr/sbin/nginx -t
EOF
chmod 440 "/etc/sudoers.d/${APP_NAME}"

# Shared git mirror for deploy.sh
if [[ -n "${REPO_URL}" && ! -d "/opt/${APP_NAME}/repo/.git" ]]; then
  sudo -u "${DEPLOY_USER}" git clone "${REPO_URL}" "/opt/${APP_NAME}/repo"
fi
# Avoid "dubious ownership" when root/pedro reads the deploy-owned mirror.
git config --system --add safe.directory "/opt/${APP_NAME}/repo" 2>/dev/null || true

if [[ ! -f "${ENV_FILE}" ]]; then
  cat >"${ENV_FILE}" <<EOF
DJANGO_SETTINGS_MODULE=${DJANGO_SETTINGS}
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
SITE_NOINDEX=${SITE_NOINDEX}
EOF
  chmod 640 "${ENV_FILE}"
  chown root:"${DEPLOY_USER}" "${ENV_FILE}"
  echo "Created ${ENV_FILE} — edit secrets, then deploy."
else
  echo "Keeping existing ${ENV_FILE}"
  # Ensure staging points at the staging settings module (idempotent upgrade).
  if [[ "${ENV_NAME}" == "staging" ]] && ! grep -q 'config.settings.staging' "${ENV_FILE}"; then
    if grep -q '^DJANGO_SETTINGS_MODULE=' "${ENV_FILE}"; then
      sed -i 's|^DJANGO_SETTINGS_MODULE=.*|DJANGO_SETTINGS_MODULE=config.settings.staging|' "${ENV_FILE}"
    else
      echo 'DJANGO_SETTINGS_MODULE=config.settings.staging' >>"${ENV_FILE}"
    fi
    echo "Updated ${ENV_FILE} → DJANGO_SETTINGS_MODULE=config.settings.staging"
  fi
fi

# systemd unit (shared template; instances are @production / @staging)
UNIT_DST="/etc/systemd/system/${APP_NAME}@.service"
sed "s/\${APP_NAME}/${APP_NAME}/g" "${SCRIPT_DIR}/systemd/app@.service.template" >"${UNIT_DST}"
systemctl daemon-reload

# Staging basic auth
export DOMAIN APP_NAME ENV_NAME STATIC_ROOT MEDIA_ROOT
export HTPASSWD_FILE
if [[ "${ENV_NAME}" == "staging" ]]; then
  if [[ ! -f "${HTPASSWD_FILE}" ]]; then
    HTPASSWD_USER="${HTPASSWD_USER:-staging}"
    HTPASSWD_PASS="${HTPASSWD_PASS:-}"
    if [[ -z "${HTPASSWD_PASS}" ]]; then
      HTPASSWD_PASS="$(openssl rand -base64 18)"
      echo "Staging basic-auth password (save it): ${HTPASSWD_PASS}"
    fi
    htpasswd -b -c "${HTPASSWD_FILE}" "${HTPASSWD_USER}" "${HTPASSWD_PASS}"
    chown root:"${DEPLOY_USER}" "${HTPASSWD_FILE}"
    chmod 640 "${HTPASSWD_FILE}"
  fi
fi

# Render nginx for this hostname only
if [[ "${NGINX_TEMPLATE}" == *"staging.conf.template" ]]; then
  envsubst '${DOMAIN} ${APP_NAME} ${ENV_NAME} ${STATIC_ROOT} ${MEDIA_ROOT} ${HTPASSWD_FILE}' \
    <"${NGINX_TEMPLATE}" >"${NGINX_AVAILABLE}"
else
  envsubst '${DOMAIN} ${APP_NAME} ${ENV_NAME} ${STATIC_ROOT} ${MEDIA_ROOT}' \
    <"${NGINX_TEMPLATE}" >"${NGINX_AVAILABLE}"
fi
ln -sfn "${NGINX_AVAILABLE}" "${NGINX_ENABLED}"
# Never remove other sites-enabled entries.
nginx -t
systemctl reload nginx

if [[ "${SKIP_CERTBOT:-0}" != "1" && ! -f "/etc/letsencrypt/live/${DOMAIN}/fullchain.pem" ]]; then
  CERTBOT_EMAIL="${CERTBOT_EMAIL:-admin@${DOMAIN}}"
  echo "Requesting certificate for ${DOMAIN}…"
  certbot --nginx -d "${DOMAIN}" --non-interactive --agree-tos -m "${CERTBOT_EMAIL}" || {
    echo "Certbot failed (DNS not ready?). HTTP site is up; retry certbot later."
  }
  # If certs now exist and we used HTTP template, upgrade to TLS template.
  if [[ -f "/etc/letsencrypt/live/${DOMAIN}/fullchain.pem" ]]; then
    if [[ "${ENV_NAME}" == "staging" ]]; then
      TPL="${SCRIPT_DIR}/nginx/staging.conf.template"
      envsubst '${DOMAIN} ${APP_NAME} ${ENV_NAME} ${STATIC_ROOT} ${MEDIA_ROOT} ${HTPASSWD_FILE}' \
        <"${TPL}" >"${NGINX_AVAILABLE}"
    else
      TPL="${SCRIPT_DIR}/nginx/site.conf.template"
      envsubst '${DOMAIN} ${APP_NAME} ${ENV_NAME} ${STATIC_ROOT} ${MEDIA_ROOT}' \
        <"${TPL}" >"${NGINX_AVAILABLE}"
    fi
    nginx -t && systemctl reload nginx
  fi
fi

systemctl enable "${APP_NAME}@${ENV_NAME}"

# Nightly backup timer (one per env)
cat >"/etc/systemd/system/${APP_NAME}-backup-${ENV_NAME}.service" <<EOF
[Unit]
Description=Backup ${APP_NAME} ${ENV_NAME}
[Service]
Type=oneshot
Environment=APP_NAME=${APP_NAME}
Environment=ENV_NAME=${ENV_NAME}
Environment=DATA_DIR=/var/lib/${APP_NAME}/${ENV_NAME}
ExecStart=/opt/${APP_NAME}/current-${ENV_NAME}/deploy/backup.sh
User=${DEPLOY_USER}
EOF
cat >"/etc/systemd/system/${APP_NAME}-backup-${ENV_NAME}.timer" <<EOF
[Unit]
Description=Nightly ${APP_NAME} ${ENV_NAME} backup
[Timer]
OnCalendar=*-*-* 03:15:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now "${APP_NAME}-backup-${ENV_NAME}.timer"

echo
echo "Environment ${ENV_NAME} ready for ${DOMAIN}"
echo "  env:     ${ENV_FILE}"
echo "  data:    /var/lib/${APP_NAME}/${ENV_NAME}"
echo "  nginx:   ${NGINX_ENABLED}"
echo "  service: ${APP_NAME}@${ENV_NAME} (enable after first deploy.sh)"
echo "Next: edit ${ENV_FILE}, then run deploy/deploy.sh ${ENV_NAME} <git-sha>"
