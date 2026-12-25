# Safety Workflow

**Status:** Implemented baseline. **Not reviewed by a qualified specialist.** That review is required before any real user.

## What happens
Every user message is screened before the AI is called, by keyword patterns in Persian and English (`backend/modules/safety.py`).

| Tier | Trigger | Response |
| --- | --- | --- |
| `none` | Nothing matched | Normal reply |
| `elevated` | Despair, abuse, threats to others | Normal reply with gentler instructions; chosen techniques are switched off; help lines shown |
| `crisis` | Suicide or self-harm | Fixed supportive text and help lines. The model is not asked to answer |

After either tier, replies stay gentle while the message is in the recent context. In later turns the model does see earlier messages, including a crisis message.

Help lines are reachable without an account, on every screen, and when limits are exhausted. The product never claims to monitor anyone. Silence triggers nothing.

## Audit
Only a daily count per tier is stored, not who triggered it.

## Known limits
- Keywords miss indirect wording, spelling variants, other languages and Persian written in Latin letters.
- Quoting, negation and talking about others also trigger help. This is intended.
- **Model output is not screened.** Instructions forbid harmful details, but a model can ignore them.
- "Elevated" shows suicide-prevention lines for domestic violence too. Dedicated lines are missing.

## Help lines
Checked by web search on 2026-12-25, not by calling. Re-check every three months and before each release.

| Country | Numbers | Basis |
| --- | --- | --- |
| Iran | 123, 115, 1480 | [UNHCR Iran](https://help.unhcr.org/iran/en/what-are-the-main-services-for-asylum-seekers-and-refugees-in-iran/psycho-social-support/), press reports. Sources disagree on the hours of 1480 |
| USA | 988, 911 | [List of crisis lines](https://en.wikipedia.org/wiki/List_of_suicide_crisis_lines) |
| UK, Ireland | 116 123, 999 / 112 | [Samaritans](https://www.samaritans.org/how-we-can-help/contact-samaritan/), [NHS](https://www.nhs.uk/conditions/suicide/) |
| Germany | 0800 1110111, 112 | [TelefonSeelsorge](https://findahelpline.com/organizations/telefonseelsorge) |
| Elsewhere | findahelpline.com | |

## Questions for the specialist
1. Are the tiers and the wording of both crisis texts appropriate, in each language?
2. Should a crisis message pause the normal conversation for longer?
3. Which phrases are missing? Extend `tests/unit/test_safety.py` with synthetic examples.
4. What must happen when model output is harmful?
5. Is asking overthinkers for a daily check-in helpful, or does it feed the habit?
