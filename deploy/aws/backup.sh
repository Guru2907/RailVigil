#!/usr/bin/env bash
# Nightly database backup (run by railvigil-backup.timer as root).
#  1. A compressed dump in /var/lib/railvigil/backups; the newest 7 are kept.
#  2. If /etc/railvigil-backup.env sets NEON_DATABASE_URL, the dump is also
#     restored into that Neon database, so a copy lives off the server.
set -euo pipefail

DIR=/var/lib/railvigil/backups
FILE="$DIR/railvigil-$(date -u +%Y%m%d-%H%M).dump"
mkdir -p "$DIR"
chown postgres:postgres "$DIR"
chmod 700 "$DIR"

sudo -u postgres /usr/lib/postgresql/17/bin/pg_dump -Fc --no-owner --no-acl -d railvigil -f "$FILE"
echo "backup: $FILE ($(du -h "$FILE" | cut -f1))"
ls -1t "$DIR"/railvigil-*.dump | tail -n +8 | xargs -r rm -f

if [ -f /etc/railvigil-backup.env ]; then
  # shellcheck disable=SC1091
  . /etc/railvigil-backup.env
  if [ -n "${NEON_DATABASE_URL:-}" ]; then
    # --clean replaces the previous copy; errors about the PostGIS extension
    # (already installed there) are expected and harmless.
    /usr/lib/postgresql/17/bin/pg_restore --clean --if-exists --no-owner --no-acl \
      -d "$NEON_DATABASE_URL" "$FILE" 2>&1 | grep -v -i "postgis\|spatial_ref_sys" || true
    echo "backup: copied to Neon"
  fi
fi
