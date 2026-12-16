#!/usr/bin/env bash
# Provision host packages + one or two app environments.
# Safe on shared droplets: does not force UFW, does not delete other nginx sites.
#
# Required:
#   DOMAIN          production hostname (unique server_name)
#   REPO_URL        git clone URL (https://… fine for public repos)
#
# Optional:
#   APP_NAME=portfolio
#   STAGING_DOMAIN  if set, also installs staging
#   DEPLOY_USER=deploy
#   SKIP_UFW=1      default on shared hosts — never force-enable UFW
#   MANAGE_UFW=1    only then allow OpenSSH/Nginx and enable UFW
#   CERTBOT_EMAIL
#
# Examples:
#   sudo -i
#   export APP_NAME=portfolio
#   export DOMAIN=portfolio.example.com
#   export STAGING_DOMAIN=portfolio-staging.example.com
#   export REPO_URL=https://github.com/hortasp/analyst-portfolio-website.git
#   bash /path/to/deploy/bootstrap.sh
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root (sudo -i)." >&2
  exit 1
fi

APP_NAME="${APP_NAME:-portfolio}"
DOMAIN="${DOMAIN:?Set DOMAIN=production.hostname}"
REPO_URL="${REPO_URL:?Set REPO_URL=https://github.com/…/….git}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"
STAGING_DOMAIN="${STAGING_DOMAIN:-}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  nginx certbot python3-certbot-nginx sqlite3 curl \
  git ca-certificates build-essential pkg-config libjpeg-dev zlib1g-dev \
  apache2-utils gettext

# Optional hardening packages — install if missing, do not reconfigure UFW by default.
apt-get install -y --no-install-recommends fail2ban ufw || true

# Install uv system-wide so the deploy user can run releases.
if [[ ! -x /usr/local/bin/uv ]]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh
  chmod a+rx /usr/local/bin/uv /usr/local/bin/uvx 2>/dev/null || chmod a+rx /usr/local/bin/uv
fi
/usr/local/bin/uv --version >/dev/null || { echo "uv install failed" >&2; exit 1; }

mkdir -p /var/www/certbot

if [[ "${MANAGE_UFW:-0}" == "1" ]]; then
  ufw allow OpenSSH
  ufw allow 'Nginx Full'
  ufw --force enable
  echo "UFW enabled (MANAGE_UFW=1)."
else
  echo "Skipping UFW changes (shared-host safe). Set MANAGE_UFW=1 only on a dedicated box."
fi

systemctl enable --now fail2ban 2>/dev/null || true

PROD_DOMAIN="${DOMAIN}"
export APP_NAME REPO_URL DEPLOY_USER
export DOMAIN="${PROD_DOMAIN}"
export ENV_NAME=production
bash "${SCRIPT_DIR}/install-env.sh"

if [[ -n "${STAGING_DOMAIN}" ]]; then
  export DOMAIN="${STAGING_DOMAIN}"
  export ENV_NAME=staging
  bash "${SCRIPT_DIR}/install-env.sh"
fi

echo
echo "Bootstrap finished for APP_NAME=${APP_NAME}."
echo "  production: ${PROD_DOMAIN}  →  ${APP_NAME}@production"
if [[ -n "${STAGING_DOMAIN}" ]]; then
  echo "  staging:    ${STAGING_DOMAIN}  →  ${APP_NAME}@staging"
fi
echo "Other nginx sites in sites-enabled were left alone."
echo
echo "1. Edit secrets:"
echo "     nano /etc/${APP_NAME}/production.env"
if [[ -n "${STAGING_DOMAIN}" ]]; then
  echo "     nano /etc/${APP_NAME}/staging.env"
fi
echo "2. First-time setup each env (release + seed + createsuperuser + OTP QR):"
echo "     sudo /opt/${APP_NAME}/bin/portfolio-setup production"
if [[ -n "${STAGING_DOMAIN}" ]]; then
  echo "     sudo /opt/${APP_NAME}/bin/portfolio-setup staging"
fi
echo "3. Later releases only:"
echo "     sudo /opt/${APP_NAME}/bin/portfolio-release production"
if [[ -n "${STAGING_DOMAIN}" ]]; then
  echo "     sudo /opt/${APP_NAME}/bin/portfolio-release staging"
fi
