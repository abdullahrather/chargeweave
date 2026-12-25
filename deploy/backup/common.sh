# What the scripts here share. They run in containers with PostgreSQL's own image.
# In /backups there is a folder for each database that there ever was, by the number PostgreSQL
# gave it. In it, `copies` has all the data at one time, and `log` every change since.
set -eu

as_postgres() {
  if [ "$(id -u)" = 0 ]; then
    chown postgres:postgres /backups
    exec gosu postgres sh "$0" "$@"
  fi
  umask 077
}

ask() { psql -XAtq -d chargeweave -v ON_ERROR_STOP=1 -c "$1"; }

say() { echo "$(date -u +'%F %T') $*"; }
