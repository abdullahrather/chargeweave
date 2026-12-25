# Copies the whole database once a day, checks the copy, and deletes what is too old.
. /scripts/common.sh
as_postgres

here=/backups/$(ask 'SELECT system_identifier FROM pg_control_system()')
mkdir -p "$here/copies"

copy() {
  rm -rf "$here/unfinished"
  rm -f "$here/copy-wanted"
  pg_basebackup -D "$here/unfinished" -Ft -Z zstd -X stream --checkpoint=fast
  pg_verifybackup -q -n "$here/unfinished"
  name=$(date -u +%Y%m%dT%H%M%SZ)
  mv "$here/unfinished" "$here/copies/$name"
  bytes=$(du -sk "$here/copies/$name" | cut -f1)000
  ask "INSERT INTO backups (bytes) VALUES ($bytes)"
  say "copied everything to $here/copies/$name, $((bytes / 1000000)) MB"
}

# The log of the last hour stays as it is, because restarts look at it.
shrink() {
  find "$here/log" -type f -name '????????????????????????' -mmin +60 | while read -r file; do
    gzip -c "$file" > "$file.unfinished"
    mv "$file.unfinished" "$file.gz"
    rm "$file"
  done
}

forget() {
  # One copy that is older than that stays, to get back to any time since.
  old=$(find "$here/copies" -mindepth 1 -maxdepth 1 -mtime "+$((KEEP_DAYS - 1))" | sort | sed '$d')
  [ -n "$old" ] || return 0
  echo "$old" | xargs rm -r
  oldest=$(ls "$here/copies" | head -1)
  # The oldest isn't always the one from earliest in the log: a restore to an earlier time goes back.
  positions=$(sed -n 's/.*"Start-LSN": "\([^"]*\)".*/\1/p' "$here"/copies/*/backup_manifest | paste -sd,)
  needed=$(ask "SELECT pg_walfile_name(min(position::pg_lsn)) FROM unnest('{$positions}'::text[]) AS position")
  for folder in "$here"/log/*; do pg_archivecleanup -x .gz "$folder" "$needed"; done
  find "$here/log" -mindepth 1 -type d -empty -delete
  say "deleted copies from before $oldest and the log up to it"
}

while :; do
  recent=$(find "$here/copies" -mindepth 1 -maxdepth 1 -mmin -1440)
  if [ -z "$recent" ] || [ -e "$here/copy-wanted" ]; then
    copy
    forget
  fi
  shrink
  sleep 60
done
