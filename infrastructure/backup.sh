#!/bin/sh
# One backup a day, kept for 30 days. A failure ends the container, and Docker starts it again.
# Conversations are already encrypted inside; usernames and dates are not, so keep these private.
set -eu
umask 077
while true; do
    file="/backups/$(date -u +%Y%m%dT%H%M%SZ)"
    pg_dump --format=custom --file="$file.part"
    pg_restore --list "$file.part" > /dev/null
    mv "$file.part" "$file.dump"
    # Small list of deleted IDs, so that a restore does not bring deleted data back.
    psql --no-align --tuples-only --output="/backups/tombstones.json.part" --command="
        SELECT coalesce(json_agg(json_build_object('table', table_name, 'id', row_id)), '[]')
        FROM deletion_tombstones"
    mv /backups/tombstones.json.part /backups/tombstones.json
    find /backups -name '*.dump' -mtime +29 -delete
    find /backups -name '*.part' -mmin +60 -delete
    [ "${1:-}" = once ] && exit 0
    sleep 86400
done
