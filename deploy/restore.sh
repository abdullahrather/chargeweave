#!/bin/sh
# Puts the database back from its backups, to how it was at the last moment or at a time in UTC:
#   ./restore.sh
#   ./restore.sh '2026-12-24 18:30:00'
# Nobody can use anything meanwhile. What is there now is kept beside it, not deleted.
set -eu
cd "$(dirname "$0")"
docker compose stop
failed=0
docker compose run --rm -T --no-deps restore "$@" || failed=1
docker compose up -d
exit $failed
