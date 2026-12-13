#!/usr/bin/env bash
# Fetches the latest code (if this is a git clone), then rebuilds and restarts Wasell.
# Database migrations run by themselves when the API starts.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
if git -C .. rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git -C .. pull --ff-only
fi
./backup.sh
docker compose up -d --build --remove-orphans
docker image prune -f >/dev/null
docker compose ps
