# Operations

**Status:** Written for one machine. Commands assume the Compose file; practise them on synthetic data first.

## Before exposing it beyond your own computer
- [ ] The roadmap gates for M4 are met.
- [ ] `APP_ENV=production` behind HTTPS. Cookies then require it.
- [ ] `SIGNUP_MODE=invite` for a closed beta.
- [ ] A database password of your own, and disk encryption on the host.
- [ ] Uvicorn's `--forwarded-allow-ips` set to your reverse proxy.
- [ ] Exactly one API process and one Telegram process.

## Numbers
`uv run python -m backend.maintenance stats` prints totals only: accounts, messages, ratings, AI use, cost, screening counts.

## Backup
```sh
C="docker compose -f infrastructure/compose.yaml"
$C exec -T database pg_dump -U wanger --format=custom wanger | age --recipient YOUR_KEY > backup.age
uv run python -m backend.maintenance export-tombstones > tombstones.json
```
Export tombstones often and store them **apart from** the backups: they list what must stay deleted, by ID only. Delete backups after 30 days.

## Restore
1. Stop the API and the bot.
2. Export the tombstones from the damaged database if it is still readable; otherwise use the newest export.
3. Restore into an empty database: `age --decrypt --identity KEY backup.age | $C exec -T database pg_restore -U wanger --dbname=wanger`
4. `uv run alembic upgrade head`
5. `uv run python -m backend.maintenance after-restore tombstones.json`. This deletes the rows again, ends all sessions, unlinks Telegram, and pauses sensitive memories until each person confirms them.
6. Start the service. Tell users what was lost.

## Incident
1. **Contain:** stop the affected process. To end every session, delete all rows from `sessions`. Revoke a leaked bot token with @BotFather; rotate other keys at their source.
2. **Record** times, actions and affected account IDs. Never copy message content.
3. **Assess** which data and how many people are affected, from metadata first.
4. **Inform** affected people and, where the law requires it, the authority. Deadlines can be as short as 72 hours.
5. **Fix**, add a test that would have caught it, and write down what was learned.

Reading private content follows "Emergency access" in the [threat model](../security/threat-model.md).
