#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup_file.dump>"
  exit 1
fi

DUMP_FILE="$1"
CONTAINER_NAME="${POSTGRES_CONTAINER:-sfm_postgres_prod}"
DB_NAME="${POSTGRES_DB:-sports_facility}"
DB_USER="${POSTGRES_USER:-sfm_app}"

if [ ! -f "${DUMP_FILE}" ]; then
  echo "Backup file not found: ${DUMP_FILE}"
  exit 1
fi

docker exec -i "${CONTAINER_NAME}" pg_restore -U "${DB_USER}" -d "${DB_NAME}" --clean --if-exists < "${DUMP_FILE}"
echo "PostgreSQL restore completed from: ${DUMP_FILE}"
