# Keeps every change, as soon as the database has written it.
. /scripts/common.sh
as_postgres

folder=/backups/$(ask 'SELECT system_identifier FROM pg_control_system()')/log
mkdir -p "$folder"
newest=$(ls "$folder" | tail -1)
going_on=$(ask "SELECT wal_status <> 'lost' FROM pg_replication_slots WHERE slot_name = 'archive'")
if [ "$going_on" != t ] || [ -z "$newest" ]; then
  # A new database, one that was restored, or nobody has fetched the log for too long. What comes
  # now doesn't follow what is here, so it gets a folder of its own, and needs a new copy.
  ask "SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE slot_name = 'archive'"
  newest=$(date -u +%Y%m%dT%H%M%SZ)
  mkdir "$folder/$newest"
  pg_receivewal -D "$folder/$newest" --slot archive --create-slot
  touch "$folder/../copy-wanted"
fi
say "writing down every change in $folder/$newest"
exec pg_receivewal -D "$folder/$newest" --slot archive --synchronous
