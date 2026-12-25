# PostgreSQL asks for a part of the log while it restores: fetch.sh <folder> <name> <where to>
for file in "$1"/log/*/"$2"; do [ -f "$file" ] && exec cp "$file" "$3"; done
for file in "$1"/log/*/"$2.gz"; do [ -f "$file" ] && exec gzip -dc "$file" > "$3"; done
# The last one isn't full yet.
for file in "$1"/log/*/"$2.partial"; do [ -f "$file" ] && exec cp "$file" "$3"; done
exit 1
