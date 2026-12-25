#!/bin/sh
# Creates .env, or adds the encryption key to an existing one. Never changes a value you have.
set -eu
cd "$(dirname "$0")/.."
umask 077
[ -f .env ] || cp .env.example .env
if ! grep -q '^DATA_ENCRYPTION_KEY=.' .env; then
    key=$(openssl rand -base64 32)
    grep -v '^DATA_ENCRYPTION_KEY=' .env > .env.new
    printf 'DATA_ENCRYPTION_KEY=%s\n' "$key" >> .env.new
    mv .env.new .env
    echo "Created DATA_ENCRYPTION_KEY in .env. Keep a copy: without it, conversations are lost."
fi
