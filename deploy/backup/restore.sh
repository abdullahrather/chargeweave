# Puts the database back: restore.sh [time] [folder in /backups]. See ../restore.sh.
. /scripts/common.sh
if [ "$(id -u)" = 0 ]; then
  mkdir -p /var/lib/postgresql/18
  chown postgres:postgres /var/lib/postgresql /var/lib/postgresql/18
  exec gosu postgres sh "$0" "$@"
fi
umask 077
time=${1:-}
data=/var/lib/postgresql/18/docker
now=$(date -u +%Y%m%dT%H%M%SZ)

from=${2:-$(cd /backups && ls -d */copies 2>/dev/null | cut -d/ -f1)}
case $from in
  '') echo "There is no copy in the folder with the backups." >&2; exit 1 ;;
  *[!0-9]*)
    echo "There are backups of several databases. Say which one after the time:" >&2
    for one in $from; do echo "  $one: copies from $(ls "/backups/$one/copies" | head -1) to $(ls "/backups/$one/copies" | tail -1)" >&2; done
    exit 1 ;;
esac
from=/backups/$from

copy=$(ls "$from/copies" | tail -1)
if [ -n "$time" ]; then
  seconds=$(date -u -d "${time%.*}" +%s) || { echo "Say the time in UTC, like '2026-12-24 18:30:00'." >&2; exit 1; }
  before=$(date -u -d "@$seconds" +%Y%m%dT%H%M%SZ)
  copy=$(ls "$from/copies" | awk -v before="$before" '$0 <= before' | tail -1)
  [ -n "$copy" ] || { echo "The oldest copy is from $(ls "$from/copies" | head -1), later than that." >&2; exit 1; }
fi
say "putting back the copy from $copy"

# Beside what is there now, which isn't touched before all of this has worked.
new=/var/lib/postgresql/unfinished-$now
failed() {
  trap - EXIT
  [ -z "${server:-}" ] || kill -s QUIT "$server" 2>/dev/null || true
  [ ! -e /tmp/log ] || tail -20 /tmp/log >&2
  rm -rf "$new" "$from/log/$now"
  echo "Nothing was restored. What was there before is as it was." >&2
  exit 1
}
trap failed EXIT

mkdir "$new"
zstd -dc "$from/copies/$copy/base.tar.zst" | tar -x -C "$new"
tar -x -C "$new/pg_wal" -f "$from/copies/$copy/pg_wal.tar"
touch "$new/recovery.signal"
say "bringing back every change ${time:+until $time UTC}"
set -- -c listen_addresses= -c "restore_command=sh /scripts/fetch.sh $from %f %p"
[ -z "$time" ] || set -- "$@" -c "recovery_target_time=$time+00" -c recovery_target_action=promote
postgres -D "$new" "$@" > /tmp/log 2>&1 &
server=$!
export PGUSER=chargeweave
until [ "$(ask 'SELECT pg_is_in_recovery()' 2>/dev/null)" = f ]; do
  kill -0 "$server" 2>/dev/null || failed
  sleep 0.5
done
last=$(sed -n 's/.*last completed transaction was at log time //p' /tmp/log | tail -1)
# From here on the log goes its own way. The database keeps all of it until log.sh fetches it, so
# that nothing is missing between this moment and the next copy.
mkdir "$from/log/$now"
ask "SELECT pg_create_physical_replication_slot('archive', true)" >/dev/null
pg_ctl -D "$new" -m fast -w stop >/dev/null
touch "$from/copy-wanted"
trap - EXIT
[ ! -e "$data" ] || mv "$data" "/var/lib/postgresql/before-$now"
mv "$new" "$data"
say "done: the last change is from ${last:-the copy itself}"
[ ! -e "/var/lib/postgresql/before-$now" ] || say "what was there before is in the same volume, in before-$now"
