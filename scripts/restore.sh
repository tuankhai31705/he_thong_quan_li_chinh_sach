#!/usr/bin/env bash
# Restore ISPLM into an EMPTY database/environment, then verify integrity.
# Usage: DATABASE_URL=postgres://.../empty_db scripts/restore.sh <backup_dir> [media_dir] [checkpoint_dir]
# Refuses to run when the target database already contains tables.
# Env: PG_BIN (dir with pg_restore/psql), PYTHON (default python), MANAGE (default src/manage.py).
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL (target, empty database) is required}"
SRC="${1:?usage: restore.sh <backup_dir> [media_dir] [checkpoint_dir]}"
MEDIA="${2:-${PRIVATE_MEDIA_ROOT:-var/private_media}}"
CHECKPOINTS="${3:-${AUDIT_CHECKPOINT_DIR:-var/audit_checkpoints}}"
PGB="${PG_BIN:+$PG_BIN/}"
PYTHON="${PYTHON:-python}"
MANAGE="${MANAGE:-src/manage.py}"

# Keep the password off the command line (visible in `ps`/Task Manager): split it into PGPASSWORD.
DB_URI="$DATABASE_URL"
if [[ "$DATABASE_URL" =~ ^(postgres(ql)?://[^:/@]+):([^@]*)@(.*)$ ]]; then
  PGPASSWORD="$(printf '%b' "${BASH_REMATCH[3]//%/\\x}")"
  export PGPASSWORD
  DB_URI="${BASH_REMATCH[1]}@${BASH_REMATCH[4]}"
fi

(cd "$SRC" && sha256sum -c SHA256SUMS)

tables="$("${PGB}psql" -tA --dbname="$DB_URI" -c "select count(*) from information_schema.tables where table_schema='public'")"
if [ "$tables" != "0" ]; then echo "Target database is not empty ($tables tables); aborting." >&2; exit 2; fi

"${PGB}pg_restore" --no-owner --exit-on-error --dbname="$DB_URI" "$SRC/db.dump"
mkdir -p "$MEDIA" "$CHECKPOINTS"
tar -C "$MEDIA" -xzf "$SRC/media.tar.gz"
tar -C "$CHECKPOINTS" -xzf "$SRC/audit_checkpoints.tar.gz"

"$PYTHON" "$MANAGE" verify_integrity
"$PYTHON" "$MANAGE" verify_audit_chain
echo "Restore verified: integrity and audit chain OK."
