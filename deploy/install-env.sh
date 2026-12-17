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
DATA_ROOT="/var/lib/${APP_NAME}/${ENV_NAME}"
STATIC_ROOT="${DATA_ROOT}/static"
MEDIA_ROOT="${DATA_ROOT}/media"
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

mkdir -p "/opt/${APP_NAME}/bin" "${DATA_ROOT}"/{media,cache,static} \
  "/etc/${APP_NAME}" "/var/backups/${APP_NAME}/${ENV_NAME}" /var/www/certbot
chown -R "${DEPLOY_USER}:${DEPLOY_USER}" "/opt/${APP_NAME}" "/var/lib/${APP_NAME}" "/var/backups/${APP_NAME}"
# nginx must traverse to static/; keep deploy ownership of contents
chmod a+x "/var/lib/${APP_NAME}" "${DATA_ROOT}"
chmod -R a+rX "${STATIC_ROOT}" "${MEDIA_ROOT}" 2>/dev/null || true

# sudoers for this app only
cat >"/etc/sudoers.d/${APP_NAME}" <<EOF
${DEPLOY_USER} ALL=(root) NOPASSWD: /bin/systemctl restart ${APP_NAME}@*, /bin/systemctl reload nginx, /usr/sbin/nginx -s reload, /usr/sbin/nginx -t
EOF
chmod 440 "/etc/sudoers.d/${APP_NAME}"

# Shared git mirror for deploy.sh
if [[ -n "${REPO_URL}" && ! -d "/opt/${APP_NAME}/repo/.git" ]]; then
  sudo -u "${DEPLOY_USER}" git clone "${REPO_URL}" "/opt/${APP_NAME}/repo"
fi
# Avoid "dubious ownership" when root or other users read the deploy-owned mirror.
git config --system --add safe.directory "/opt/${APP_NAME}/repo" 2>/dev/null || true

# Install / refresh release + first-time setup wrappers
install -m 755 "${SCRIPT_DIR}/portfolio-release" "/opt/${APP_NAME}/bin/portfolio-release"
install -m 755 "${SCRIPT_DIR}/portfolio-setup" "/opt/${APP_NAME}/bin/portfolio-setup"
# Convenience symlinks when APP_NAME=portfolio
if [[ "${APP_NAME}" == "portfolio" ]]; then
  ln -sfn "/opt/${APP_NAME}/bin/portfolio-release" /usr/local/sbin/portfolio-release
  ln -sfn "/opt/${APP_NAME}/bin/portfolio-setup" /usr/local/sbin/portfolio-setup
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  cat >"${ENV_FILE}" <<EOF
DJANGO_SETTINGS_MODULE=${DJANGO_SETTINGS}
DJANGO_SECRET_KEY=$(openssl rand -hex 32)
DJANGO_ALLOWED_HOSTS=${DOMAIN}
DJANGO_CSRF_TRUSTED_ORIGINS=https://${DOMAIN}
DATA_DIR=${DATA_ROOT}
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
  echo "Created ${ENV_FILE} — edit secrets, then release."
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
# Always enforce readable-by-deploy (and not world-readable)
chown root:"${DEPLOY_USER}" "${ENV_FILE}"
chmod 640 "${ENV_FILE}"

# systemd unit (shared template; instances are @production / @staging)
UNIT_DST="/etc/systemd/system/${APP_NAME}@.service"
sed "s/\${APP_NAME}/${APP_NAME}/g" "${SCRIPT_DIR}/systemd/app@.service.template" >"${UNIT_DST}"
systemctl daemon-reload

# Staging basic auth — nginx (www-data) must read the htpasswd file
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
  fi
  chown root:www-data "${HTPASSWD_FILE}"
  chmod 640 "${HTPASSWD_FILE}"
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
Environment=DATA_DIR=${DATA_ROOT}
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
echo "  data:    ${DATA_ROOT}"
echo "  nginx:   ${NGINX_ENABLED}"
echo "  service: ${APP_NAME}@${ENV_NAME} (starts after first release)"
echo "Next: edit ${ENV_FILE}, then first-time setup (release + seed + admin + OTP):"
echo "  sudo /opt/${APP_NAME}/bin/portfolio-setup ${ENV_NAME}"
echo "Later releases only:"
echo "  sudo /opt/${APP_NAME}/bin/portfolio-release ${ENV_NAME}"
