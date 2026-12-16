#!/usr/bin/env bash
# Nightly SQLite + media backup. Configure via environment or /etc/<app>/<env>.env
set -euo pipefail

APP_NAME="${APP_NAME:-portfolio}"
ENV_NAME="${ENV_NAME:-production}"
DATA_DIR="${DATA_DIR:-/var/lib/${APP_NAME}/${ENV_NAME}}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/${APP_NAME}/${ENV_NAME}}"
KEEP_DAYS="${KEEP_DAYS:-14}"
# Optional S3-compatible upload (DigitalOcean Spaces, MinIO, AWS):
#   S3_ENDPOINT S3_BUCKET S3_ACCESS_KEY S3_SECRET_KEY S3_REGION

mkdir -p "${BACKUP_DIR}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
db_backup="${BACKUP_DIR}/db-${stamp}.sqlite3"
media_backup="${BACKUP_DIR}/media-${stamp}.tar.gz"

sqlite3 "${DATA_DIR}/db.sqlite3" ".backup '${db_backup}'"
gzip -f "${db_backup}"
tar -C "${DATA_DIR}" -czf "${media_backup}" media

find "${BACKUP_DIR}" -type f -mtime "+${KEEP_DAYS}" -delete

if [[ -n "${S3_BUCKET:-}" && -n "${S3_ENDPOINT:-}" ]]; then
  export AWS_ACCESS_KEY_ID="${S3_ACCESS_KEY}"
  export AWS_SECRET_ACCESS_KEY="${S3_SECRET_KEY}"
  export AWS_DEFAULT_REGION="${S3_REGION:-us-east-1}"
  aws --endpoint-url "${S3_ENDPOINT}" s3 cp "${db_backup}.gz" "s3://${S3_BUCKET}/${ENV_NAME}/"
  aws --endpoint-url "${S3_ENDPOINT}" s3 cp "${media_backup}" "s3://${S3_BUCKET}/${ENV_NAME}/"
fi

echo "Backup complete: ${db_backup}.gz ${media_backup}"
