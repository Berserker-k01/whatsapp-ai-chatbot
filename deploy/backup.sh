#!/usr/bin/env bash
# Dumps both databases (Wasell and the QR gateway) to backups/, compressed, and deletes old dumps.
# Run by cron every night (see install.sh). Restore: see README.md.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
keep="$(grep -E '^BACKUP_KEEP_DAYS=' .env 2>/dev/null | cut -d= -f2)"
mkdir -p backups && chmod 700 backups
file="backups/wasell-$(date +%Y%m%d-%H%M%S).sql.gz"
umask 077
docker compose exec -T postgres pg_dumpall -U wasell --clean --if-exists | gzip > "$file.part"
mv "$file.part" "$file"
find backups -name 'wasell-*.sql.gz' -mtime +"${keep:-14}" -delete
echo "$(date -Is) backup written: $file ($(du -h "$file" | cut -f1))"
