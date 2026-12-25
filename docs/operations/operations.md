# Operations

**Status:** Written for one machine. Commands assume the Compose file; practise them on synthetic data first.

## Put it on a public server
You need a small Linux server with Docker, and a domain name that points to it. The software is free; the server and domain may not be. A real language model needs about 12 GB of free memory; the demo needs under 1 GB.

- [ ] Reviews signed in the [checklist](../safety/review-checklist.md). Without them, use invited testers with invented content only.
- [ ] Disk encryption on, and only ports 22, 80 and 443 open.
- [ ] `make env`, then set in `.env`: `DOMAIN`, `POSTGRES_PASSWORD`, `APP_DATABASE_PASSWORD`, `OPERATOR_CONTACT`, `SIGNUP_MODE=invite`, `SIGNUP_INVITE_CODE`. For alerts also `TELEGRAM_BOT_TOKEN` and `OPERATOR_TELEGRAM_ID`; send your bot a message first.
- [ ] Store a copy of `DATA_ENCRYPTION_KEY` somewhere other than the server and the backups. **If it is lost, all conversations are lost.**

```sh
C="docker compose --env-file .env -f infrastructure/compose.yaml -f infrastructure/compose.production.yaml"
$C --profile app --profile telegram --profile monitor up --build --detach
```

This adds HTTPS certificates (Caddy), a daily backup, and Telegram alerts when the service stops answering or backups stop. PostgreSQL's password is set at its first start only; change it later with `ALTER ROLE`.

The monitor runs on the same machine, so it cannot report that the machine itself is down. Point any free external uptime service at `https://DOMAIN/health/ready`; it reveals nothing private.

Run exactly one API process and one Telegram process: rate limits live in their memory.

CI runs `infrastructure/test-production.sh` on every push: it starts this setup with a local certificate, makes a backup, destroys the database and restores it.

## Numbers
`$C run --rm prepare python -m backend.maintenance stats` prints totals only: accounts, messages, ratings, AI use, cost, screening counts.

## Backup
Files appear in `backups/` once a day and are deleted after 30 days. Texts inside are encrypted; usernames and dates are not. **Copy them to another place yourself, automatically**, for example with `rsync`; a backup on the same disk does not survive the disk. `tombstones.json` lists the IDs of deleted rows: always keep the newest one.

## Restore
1. `$C --profile app --profile telegram --profile monitor down`, and keep the newest `tombstones.json`. If the damaged database is still readable, make a last one: `$C run --rm backup once`.
2. Move the old volume away (or delete it with `docker volume rm wanger-overthinkers_database`), then `$C up --detach --wait database`.
3. Restore:
```sh
$C exec -T database psql -U wanger wanger -c "CREATE ROLE wanger_app NOLOGIN"
$C exec -T database pg_restore -U wanger --exit-on-error --dbname=wanger < backups/FILE.dump
$C run --rm -T prepare sh -c "alembic upgrade head && python -m backend.maintenance after-restore /dev/stdin" < backups/tombstones.json
```
The last command deletes again what users had deleted, ends all sessions, unlinks Telegram, and pauses sensitive memories until each person confirms them.
4. Start everything again. Tell users what was lost.

## Incident
1. **Contain:** stop the affected process. To end every session, delete all rows from `sessions`. Revoke a leaked bot token with @BotFather; rotate other keys at their source.
2. **Record** times, actions and affected account IDs. Never copy message content.
3. **Assess** which data and how many people are affected, from metadata first.
4. **Inform** affected people and, where the law requires it, the authority. Deadlines can be as short as 72 hours.
5. **Fix**, add a test that would have caught it, and write down what was learned.

Reading private content follows "Emergency access" in the [threat model](../security/threat-model.md).
