#!/usr/bin/env bash
# Deploy a git SHA to an environment on the droplet.
# Usage: deploy.sh <production|staging> <git-sha>
set -euo pipefail

ENV_NAME="${1:?environment required}"
SHA="${2:?git sha required}"
APP_NAME="${APP_NAME:-portfolio}"
APP_ROOT="${APP_ROOT:-/opt/${APP_NAME}}"
DATA_DIR="${DATA_DIR:-/var/lib/${APP_NAME}/${ENV_NAME}}"
SERVICE="${APP_NAME}@${ENV_NAME}"
REPO="${APP_ROOT}/repo"
RELEASES="${APP_ROOT}/releases"
CURRENT="${APP_ROOT}/current"
RELEASE="${RELEASES}/${SHA}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:${APP_PORT:-8000}/healthz}"

mkdir -p "${RELEASES}" "${DATA_DIR}"/{media,cache,static}

if [[ ! -d "${RELEASE}" ]]; then
  git -C "${REPO}" fetch --depth=1 origin "${SHA}"
  mkdir -p "${RELEASE}"
  git -C "${REPO}" archive "${SHA}" | tar -x -C "${RELEASE}"
fi

cd "${RELEASE}"
if [[ ! -d .venv ]]; then
  uv venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
uv sync --frozen --no-dev
export DJANGO_SETTINGS_MODULE=config.settings.prod
export DATA_DIR
set -a
# shellcheck disable=SC1090
source "/etc/${APP_NAME}/${ENV_NAME}.env"
set +a

PREVIOUS="$(readlink -f "${CURRENT}" || true)"
"${RELEASE}/deploy/backup.sh" || true

"${RELEASE}/.venv/bin/python" manage.py migrate --noinput
"${RELEASE}/.venv/bin/python" manage.py compilemessages
"${RELEASE}/.venv/bin/python" manage.py collectstatic --noinput

ln -sfn "${RELEASE}" "${CURRENT}"
sudo systemctl restart "${SERVICE}"

ok=0
for _ in $(seq 1 30); do
  if curl -fsS "${HEALTH_URL}" >/dev/null 2>&1; then
    ok=1
    break
  fi
  sleep 1
done

if [[ "${ok}" -ne 1 ]]; then
  echo "Health check failed; rolling back"
  if [[ -n "${PREVIOUS}" && -d "${PREVIOUS}" ]]; then
    ln -sfn "${PREVIOUS}" "${CURRENT}"
    sudo systemctl restart "${SERVICE}"
  fi
  exit 1
fi

# Keep the last 5 releases
ls -1dt "${RELEASES}"/* 2>/dev/null | tail -n +6 | xargs -r rm -rf
echo "Deployed ${SHA} to ${ENV_NAME}"
