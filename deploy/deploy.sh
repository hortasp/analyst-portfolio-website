#!/usr/bin/env bash
# Deploy a git SHA to one environment on the droplet.
# Usage: deploy.sh <production|staging> <git-sha>
#
# Per-environment code symlink and gunicorn socket so staging and production
# coexist on the same host (and alongside unrelated nginx sites).
#
# Env vars:
#   APP_NAME=portfolio
#   HEALTH_URL=https://that-env-hostname/healthz   (required for a real check)
#   DATA_DIR overrides /var/lib/${APP_NAME}/${ENV_NAME} if set in the env file
set -euo pipefail

ENV_NAME="${1:?environment required (production|staging)}"
SHA="${2:?git sha required}"
APP_NAME="${APP_NAME:-portfolio}"
APP_ROOT="${APP_ROOT:-/opt/${APP_NAME}}"
DATA_DIR="${DATA_DIR:-/var/lib/${APP_NAME}/${ENV_NAME}}"
SERVICE="${APP_NAME}@${ENV_NAME}"
REPO="${APP_ROOT}/repo"
RELEASES="${APP_ROOT}/releases"
CURRENT="${APP_ROOT}/current-${ENV_NAME}"
RELEASE="${RELEASES}/${SHA}"
HEALTH_URL="${HEALTH_URL:-}"

if [[ ! -d "${REPO}/.git" ]]; then
  echo "Missing ${REPO}. Clone the app repo there first (bootstrap/install-env)." >&2
  exit 1
fi

# uv is installed for root in bootstrap; ensure deploy can find it.
export PATH="/usr/local/bin:${HOME}/.local/bin:${PATH}"
UV_BIN="$(command -v uv || true)"
if [[ -z "${UV_BIN}" ]]; then
  echo "uv not found on PATH. As root: curl -LsSf https://astral.sh/uv/install.sh | sh && ln -sf /root/.local/bin/uv /usr/local/bin/uv" >&2
  exit 1
fi

if [[ ! -d "${DATA_DIR}" ]]; then
  echo "Missing ${DATA_DIR}. Run install-env.sh for ENV_NAME=${ENV_NAME} as root first." >&2
  exit 1
fi

mkdir -p "${RELEASES}" "${DATA_DIR}"/{media,cache,static}

if [[ ! -d "${RELEASE}" ]]; then
  git -C "${REPO}" fetch --depth=1 origin "${SHA}" || git -C "${REPO}" fetch origin "${SHA}"
  mkdir -p "${RELEASE}"
  git -C "${REPO}" archive "${SHA}" | tar -x -C "${RELEASE}"
fi

cd "${RELEASE}"
if [[ ! -d .venv ]]; then
  "${UV_BIN}" venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
"${UV_BIN}" sync --frozen --no-dev
set -a
# shellcheck disable=SC1090
source "/etc/${APP_NAME}/${ENV_NAME}.env"
set +a
# Prefer values from the env file (staging uses config.settings.staging + DEBUG).
DATA_DIR="${DATA_DIR:-/var/lib/${APP_NAME}/${ENV_NAME}}"
export DATA_DIR
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.prod}"

PREVIOUS="$(readlink -f "${CURRENT}" || true)"
if [[ -x "${RELEASE}/deploy/backup.sh" ]]; then
  "${RELEASE}/deploy/backup.sh" || true
elif [[ -n "${PREVIOUS}" && -x "${PREVIOUS}/deploy/backup.sh" ]]; then
  "${PREVIOUS}/deploy/backup.sh" || true
fi

"${RELEASE}/.venv/bin/python" manage.py migrate --noinput
"${RELEASE}/.venv/bin/python" manage.py compilemessages
"${RELEASE}/.venv/bin/python" manage.py collectstatic --noinput

ln -sfn "${RELEASE}" "${CURRENT}"
sudo systemctl restart "${SERVICE}"

if [[ -z "${HEALTH_URL}" ]]; then
  echo "WARNING: HEALTH_URL unset; skipping health check. Set HEALTH_URL=https://<this-env-host>/healthz"
else
  ok=0
  for _ in $(seq 1 30); do
    if curl -fsS "${HEALTH_URL}" >/dev/null 2>&1; then
      ok=1
      break
    fi
    sleep 1
  done

  if [[ "${ok}" -ne 1 ]]; then
    echo "Health check failed for ${HEALTH_URL}; rolling back"
    if [[ -n "${PREVIOUS}" && -d "${PREVIOUS}" ]]; then
      ln -sfn "${PREVIOUS}" "${CURRENT}"
      sudo systemctl restart "${SERVICE}"
    fi
    exit 1
  fi
fi

# Keep the last 8 release trees (shared across envs; both may pin different SHAs)
ls -1dt "${RELEASES}"/* 2>/dev/null | tail -n +9 | xargs -r rm -rf
echo "Deployed ${SHA} to ${ENV_NAME} (${CURRENT})"
