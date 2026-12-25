# Data-Flow Map

**Status:** Matches the implementation. Retention needs legal review.

```mermaid
flowchart LR
  user([User])
  subgraph third1[Telegram]
    tg[Bot platform]
  end
  subgraph wanger[Wanger control]
    web[Web client]
    api[Backend]
    db[(PostgreSQL, texts encrypted)]
    logs[Logs: metadata only]
    backup[(Encrypted backups)]
  end
  subgraph third2[AI provider]
    ai[Model API]
  end
  user --> web -->|HTTPS, same origin| api
  user --> tg -->|long polling| api
  api --> db --> backup
  api --> logs
  api -->|minimum context, unless self-hosted| ai
```

## Where private content leaves Wanger's control
| Recipient | What it receives | Required control |
| --- | --- | --- |
| Telegram | Everything written to or by the bot. Bot chats are **not** end-to-end encrypted. | Tell the user before linking. Deleting data here does not delete it from Telegram. |
| AI provider (none with the demo or a self-hosted model) | Current message, selected history, relevant memory, goals the user chose to share. For the safety check also the text of saved goals and exercises. | No account IDs, names, or contact data added by us. Before choosing a provider, confirm its terms on training, retention, and region. |

## Categories
Retention periods are proposals and need owner and legal review.

**Not automated yet:** log expiry depends on the host. Backups expire after 30 days with the production setup. Usage rows are not removed after 13 months.

| Category | Purpose | Access | Proposed retention | Deletion |
| --- | --- | --- | --- | --- |
| Account, identities | Sign-in | Auth code | Life of account | With account |
| Settings | Personalization | Owner | Life of account | With account |
| Conversations | Provide replies | Owner; AI provider per request | Until the user deletes them | Immediate in primary storage |
| Goals, exercises | Self-reflection | Owner; AI provider for the safety check, and shared goals per request | Until deleted | Immediate |
| Memory | Continuity | Owner; AI provider per request | Until deleted or expired | Immediate, with derived data |
| Consent records | Prove permission | Owner; audited admin | Life of account | With account, subject to legal advice |
| AI usage | Cost control | Operations | 13 months | Unlink from account on deletion |
| Operational logs | Reliability | Operations | 30 days | Automatic expiry |
| Backups | Recovery | Restricted operations | 30 days | Expiry; tombstones reapplied on restore |

Billing and connector data are outside the MVP.

## Logging rule in force
Logs contain request ID, method, route template, status, and duration. Raw URLs, bodies, and exception messages are excluded; tests in `tests/unit/test_api.py` enforce this.
