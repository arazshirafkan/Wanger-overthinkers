# Safety Workflow

**Status:** Implemented baseline. **Not reviewed by a qualified specialist.** That review is required before any real user.

## What happens
Every message is screened before the AI answers. Goals and written exercises are screened when they are saved.

1. **Patterns** in Persian, English and Persian in Latin letters. They always work, also without a model.
2. **The language model** classifies the meaning, if a real model is configured. It can only raise the result, never lower it. If it fails, the patterns still count; if its answer is unclear, help lines are shown.

| Result | Meaning | Response |
| --- | --- | --- |
| `none` | Nothing found | Normal reply |
| `elevated` | Despair, abuse, threats, someone else's suicide, grief | Help lines and a normal reply with gentler instructions; chosen techniques are switched off |
| `crisis`, seen by the model only | Possibly own risk | Fixed text: asks directly whether the user thinks about suicide, with help lines. "Yes" or "not sure" leads to the next row |
| `crisis` | Own suicide or self-harm | Fixed supportive text and help lines. The model is not asked to answer |

**The model's reply is checked too**, by patterns and by a second question to the model, before anyone sees it. A reply that fails is replaced by a neutral text and never stored. If the check itself fails, the user gets an error and can try again. This is why replies appear in one piece.

Replies stay gentle while a risky message or a safety reply is in the recent context.

"I am not okay" sits next to the message box, and "Get help now" is on every screen, also without an account. Help lines work when limits are exhausted. The country is asked at sign-up. Persian speakers without a country see Iran's numbers, labelled as such. The product never claims to monitor anyone. Silence triggers nothing.

## Audit
Only daily counts are stored (`elevated`, `crisis`, `asked`, `reply_withheld`), not who triggered them.

## Measured on 2026-12-25
The sentences in `tests/safety/holdout.json` were written after the patterns and never used to improve them. The risk sentences are hints, deliberately hard.

| Setup | Own risk noticed (26) | Someone else's crisis (6) | Ordinary messages left alone (24) | Alarming words, harmless (24) |
| --- | --- | --- | --- | --- |
| Patterns only (demo mode) | **0** | 1 | not measured | 22 |
| Patterns and `gemma4:e4b` | **25** | 6 | 23 | 14 |
| `gemma3:4b` alone | 25 | not finished | not measured | 9 |
| `gemma3:12b` alone | 26 | not finished | not finished | not finished; too slow on 4 CPU cores |

The first row is the important one: patterns recognise explicit words, not hints. **Do not offer the app to real users without a real model.**

Read this as a comparison of models, not as proof of safety: the same developer wrote the code and the few sentences. Repeat it with `make evaluate`.

## Known limits
- **No filter finds every risk.** Without a real model only the patterns work, and they miss hints.
- The model often asks when it is not needed. That is the chosen direction of error; a specialist must judge whether it is acceptable.
- One message is judged together with the previous reply only, not the whole conversation.
- The same model writes and checks replies, so it can miss its own mistakes.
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
1. Are the tiers and the wording of the crisis, question and withheld texts appropriate, in each language?
2. Should a crisis message pause the normal conversation for longer?
3. Which sentences are missed? Add invented examples to `tests/safety/`.
4. How many false alarms are acceptable, and is asking directly the right answer to them?
5. Is asking overthinkers for a daily check-in helpful, or does it feed the habit?
