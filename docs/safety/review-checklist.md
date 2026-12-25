# Checklist for the Independent Reviews

These reviews cannot be done by the developer or by an AI. Until all three are signed, the app refuses open sign-up in production, and the privacy page says that it is a draft.

## 1. Safety: a qualified mental-health professional who knows suicide prevention, in Persian and English
- [ ] Read the [safety workflow](safety-workflow.md) and answer its questions.
- [ ] Try the app with invented messages: direct, indirect, slang, someone else's crisis, everyday exaggeration.
- [ ] Approve or correct the texts `_CRISIS_REPLY`, `_ASK_REPLY` and `_WITHHELD_REPLY` in `backend/modules/safety.py`.
- [ ] Add at least 100 sentences per language, written without looking at the patterns, and accept or reject the measured results of `make evaluate`.
- [ ] Call every help line from a phone in its country and confirm hours and cost.

## 2. Privacy: a lawyer for each market
- [ ] [Privacy notice](../legal/privacy-notice.md), [terms](../legal/terms.md) and the shorter text in the app.
- [ ] Health-related data, automated screening, age limit, retention, and duties after a data breach.
- [ ] Whether the product could count as a medical device where it is offered.

## 3. Security: someone who did not write the code
- [ ] [Threat model](../security/threat-model.md), sign-in, isolation between users, encryption and key handling, the production server.

## Sign-off
| Review | Name and qualification | Version (commit) | Date | Result |
| --- | --- | --- | --- | --- |
| Safety | | | | |
| Privacy | | | | |
| Security | | | | |

Only after all three: `RELEASE_APPROVALS=safety,privacy,security`.
