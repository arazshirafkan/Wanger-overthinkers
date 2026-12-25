#!/bin/sh
# Starts the production setup on this machine with a local certificate, then backs up, destroys
# the database and restores it. DELETES THE LOCAL DATABASE: meant for CI and empty machines.
set -eu
cd "$(dirname "$0")/.."
[ "${CI:-}" = true ] || { echo "Set CI=true if this machine holds no data you need."; exit 1; }
rm -f .env
infrastructure/create-env.sh
cat >> .env <<VALUES
DOMAIN=localhost
HTTP_PORT=8080
HTTPS_PORT=8443
SIGNUP_MODE=invite
SIGNUP_INVITE_CODE=test-invite
POSTGRES_PASSWORD=$(openssl rand -hex 24)
APP_DATABASE_PASSWORD=$(openssl rand -hex 24)
VALUES
C="docker compose --env-file .env -f infrastructure/compose.yaml -f infrastructure/compose.production.yaml --profile app"
call() { curl --silent --show-error --fail --insecure --cookie-jar cookies --cookie cookies \
    --header 'X-Wanger-Client: test' --header 'Content-Type: application/json' "$@"; }
ready() { call --retry 30 --retry-delay 2 --retry-all-errors --output /dev/null https://localhost:8443/health/ready; }

$C --profile telegram down --volumes
mkdir -p backups
$C up --build --detach
ready
call --data '{"username":"drill","password":"correct horse battery","is_adult":true,"invite_code":"test-invite"}' \
    --output /dev/null https://localhost:8443/api/auth/sign-up
call --data '{"title":"survive the drill"}' --output /dev/null https://localhost:8443/api/goals
# The app itself must not be reachable around Caddy.
if curl --silent --max-time 2 --output /dev/null http://localhost:8000/health/live; then exit 1; fi

$C run --rm backup once
newest=$(sudo sh -c 'ls backups/*.dump' | tail -1)
if sudo grep --quiet "survive the drill" "$newest"; then echo "Readable text in the backup"; exit 1; fi

$C down --volumes
$C up --detach --wait database
sudo cat "$newest" | $C exec -T database sh -c 'psql -qU wanger wanger -c "CREATE ROLE wanger_app NOLOGIN" && pg_restore -U wanger --exit-on-error --dbname=wanger'
sudo cat backups/tombstones.json | $C run --rm -T prepare \
    sh -c 'alembic upgrade head && python -m backend.maintenance after-restore /dev/stdin'
$C up --detach
ready
call --data '{"username":"drill","password":"correct horse battery"}' https://localhost:8443/api/auth/sign-in
call https://localhost:8443/api/goals | grep "survive the drill"
rm -f cookies
echo "The production setup works, and a backup can be restored."
