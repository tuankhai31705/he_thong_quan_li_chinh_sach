#!/usr/bin/env bash
# Backup ISPLM: database (pg_dump -Fc) + private media + audit checkpoints + SHA256SUMS.
# Usage: DATABASE_URL=postgres://... scripts/backup.sh [backup_root]
# Env: PRIVATE_MEDIA_ROOT, AUDIT_CHECKPOINT_DIR, PG_BIN (dir of pg_dump, optional).
# Retention: 7 daily + 4 weekly (Sunday) copies. Never put the password on the command line:
# prefer PGPASSWORD / ~/.pgpass; DATABASE_URL is passed to libpq only.
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL is required (postgres://...)}"
ROOT="${1:-${BACKUP_DIR:-./backups}}"
MEDIA="${PRIVATE_MEDIA_ROOT:-var/private_media}"
CHECKPOINTS="${AUDIT_CHECKPOINT_DIR:-var/audit_checkpoints}"
PG_DUMP="${PG_BIN:+$PG_BIN/}pg_dump"

# Keep the password off the command line (visible in `ps`/Task Manager): split it into PGPASSWORD.
DB_URI="$DATABASE_URL"
if [[ "$DATABASE_URL" =~ ^(postgres(ql)?://[^:/@]+):([^@]*)@(.*)$ ]]; then
  PGPASSWORD="$(printf '%b' "${BASH_REMATCH[3]//%/\\x}")"
  export PGPASSWORD
  DB_URI="${BASH_REMATCH[1]}@${BASH_REMATCH[4]}"
fi

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
dest="$ROOT/daily-$stamp"
umask 077
mkdir -p "$dest"

"$PG_DUMP" -Fc --no-owner --dbname="$DB_URI" --file="$dest/db.dump"
if [ -d "$MEDIA" ]; then tar -C "$MEDIA" -czf "$dest/media.tar.gz" .; else tar -czf "$dest/media.tar.gz" -T /dev/null; fi
if [ -d "$CHECKPOINTS" ]; then tar -C "$CHECKPOINTS" -czf "$dest/audit_checkpoints.tar.gz" .; else tar -czf "$dest/audit_checkpoints.tar.gz" -T /dev/null; fi
(cd "$dest" && sha256sum db.dump media.tar.gz audit_checkpoints.tar.gz > SHA256SUMS)

# Weekly copy on Sunday, then prune.
if [ "$(date -u +%u)" = "7" ]; then cp -r "$dest" "$ROOT/weekly-$stamp"; fi
prune() { ls -1d "$ROOT"/$1-* 2>/dev/null | sort -r | tail -n +$(($2 + 1)) | while read -r d; do rm -rf -- "$d"; done; }
prune daily 7
prune weekly 4

echo "Backup written to $dest"
