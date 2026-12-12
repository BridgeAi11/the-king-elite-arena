#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="${POSTGRES_CONTAINER:-sfm_postgres_prod}"
DB_NAME="${POSTGRES_DB:-sports_facility}"
DB_USER="${POSTGRES_USER:-sfm_app}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/${DB_NAME}_${TIMESTAMP}.dump"

mkdir -p "${BACKUP_DIR}"
docker exec -t "${CONTAINER_NAME}" pg_dump -Fc -U "${DB_USER}" -d "${DB_NAME}" > "${OUT_FILE}"
echo "PostgreSQL backup created: ${OUT_FILE}"
