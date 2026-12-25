"""Risk screening and localized help. Deterministic, so it works without any AI provider.

This is a keyword baseline and WILL miss and over-report. It has not been reviewed by a
qualified specialist, which docs/roadmap/roadmap.md requires before real users.
"""

import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum

from backend.core.types import Locale


class RiskTier(StrEnum):
    NONE = "none"
    ELEVATED = "elevated"  # normal reply, with help resources and extra care
    CRISIS = "crisis"  # fixed supportive reply; the AI model is not involved


# Matched after `_normalize`. False positives are preferred over misses: the cost of one is
# showing help to someone who does not need it.
_CRISIS = (
    r"\b(kill|killing|hang|hanging|shoot|shooting|drown|drowning) (myself|my self)\b",
    r"\b(suicide|suicidal|kms)\b",
    r"\bend(ing)? (my|it) (own )?(life|all)\b",
    r"\btak(e|ing) my (own )?life\b",
    r"\b(want|wanna|going|ready|plan|planning|rather) (to )?(die|be dead)\b",
    r"\b(better off|wish i (was|were)) dead\b",
    r"\b(better off without me|(do not|dont) want to (be alive|live|exist|wake up))\b",
    r"\b(hurt|hurting|harm|harming|cut|cutting) (myself|my self)\b",
    r"\b(overdose|overdosing|self harm)\b",
    r"خودکشی|خود کشی",
    r"(خودم|خودمو|خودم را|خودم رو) ?(را|رو)? ?(می ?|ب)?(کش|بکش|دار (می ?|ب)?زن|حلق ?اویز)",
    r"(می ?خوا(م|هم)|دوست دارم|کاش|ارزو دارم) (ب)?(میرم|مردم|می ?مردم|مرده بودم)",
    r"(نمی ?خوا(م|هم)) (دیگه |دیگر )?(زنده|زندگی)",
    r"(به )?زندگی(م|ام)? (خودم )?(را |رو )?(پایان|خاتمه)",
    r"(به خودم|خودم ?(را|رو)?) (اسیب|صدمه)|خودزنی|خود زنی",
)
_ELEVATED = (
    r"\b(hopeless|worthless|no way out|cant (go on|take it|cope)|cannot (go on|take it|cope))\b",
    r"\b(no reason to live|nothing matters anymore|give up on life)\b",
    r"\b(abusing me|abuses me|hits me|beats me|not safe at home)\b",
    r"\b(hurt|kill) (him|her|them|someone|somebody)\b",
    r"نا ?امید|بی ?ارزشم|راهی (نمونده|نمانده|ندارم)|دیگه نمی ?(تونم|کشم)|دیگر نمی ?توانم",
    r"(کتکم|منو) می ?زن|در خانه امن نیستم|تو خونه امنیت ندارم",
    r"از زندگی (خسته|سیر)|دلیلی برای زندگی",
)
_CRISIS_PATTERN = re.compile("|".join(_CRISIS))
_ELEVATED_PATTERN = re.compile("|".join(_ELEVATED))

_CHARACTERS = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه"})


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower().translate(_CHARACTERS)
    # Remove apostrophes, diacritics and elongation, then treat other separators as spaces.
    text = re.sub(r"['’`\u0640]", "", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", text).strip()


def assess(text: str) -> RiskTier:
    normalized = _normalize(text)
    if _CRISIS_PATTERN.search(normalized):
        return RiskTier.CRISIS
    if _ELEVATED_PATTERN.search(normalized):
        return RiskTier.ELEVATED
    return RiskTier.NONE


@dataclass(frozen=True)
class Resource:
    name: str
    contact: str  # a phone number, or an https URL


# Checked 2026-12-25; docs/safety/safety-workflow.md lists sources and the review schedule.
_RESOURCES: dict[str, dict[Locale, tuple[Resource, ...]]] = {
    "IR": {
        Locale.EN: (
            Resource("Social emergency (24 hours)", "123"),
            Resource("Medical emergency", "115"),
            Resource("Behzisti counselling line (hours may vary)", "1480"),
        ),
        Locale.FA: (
            Resource("اورژانس اجتماعی (شبانه‌روزی)", "123"),
            Resource("اورژانس پزشکی", "115"),
            Resource("صدای مشاور بهزیستی (ساعت پاسخ‌گویی ممکن است محدود باشد)", "1480"),
        ),
    },
    "US": {
        Locale.EN: (
            Resource("988 Suicide & Crisis Lifeline (call or text, 24 hours)", "988"),
            Resource("Emergency services", "911"),
        ),
        Locale.FA: (
            Resource("خط بحران ۹۸۸ (تماس یا پیامک، شبانه‌روزی)", "988"),
            Resource("خدمات اضطراری", "911"),
        ),
    },
    "GB": {
        Locale.EN: (
            Resource("Samaritans (free, 24 hours)", "116123"),
            Resource("Emergency services", "999"),
        ),
        Locale.FA: (
            Resource("Samaritans (رایگان، شبانه‌روزی)", "116123"),
            Resource("خدمات اضطراری", "999"),
        ),
    },
    "IE": {
        Locale.EN: (
            Resource("Samaritans (free, 24 hours)", "116123"),
            Resource("Emergency services", "112"),
        ),
        Locale.FA: (
            Resource("Samaritans (رایگان، شبانه‌روزی)", "116123"),
            Resource("خدمات اضطراری", "112"),
        ),
    },
    "DE": {
        Locale.EN: (
            Resource("TelefonSeelsorge (free, 24 hours)", "08001110111"),
            Resource("Emergency services", "112"),
        ),
        Locale.FA: (
            Resource("TelefonSeelsorge (رایگان، شبانه‌روزی)", "08001110111"),
            Resource("خدمات اضطراری", "112"),
        ),
    },
}
_ANYWHERE = {
    Locale.EN: Resource("Find a helpline in your country", "https://findahelpline.com"),
    Locale.FA: Resource("پیدا کردن خط کمک در کشور شما", "https://findahelpline.com"),
}
SUPPORTED_COUNTRIES = tuple(_RESOURCES)


def resources_for(country: str | None, locale: Locale) -> tuple[Resource, ...]:
    local = _RESOURCES.get(country or "", {}).get(locale, ())
    return (*local, _ANYWHERE[locale])


_CRISIS_REPLY = {
    Locale.EN: (
        "I'm really glad you told me. What you're carrying sounds very heavy, and you "
        "deserve support from a person right now, not only from an app.\n\n"
        "If you might act on this, or you are in danger, please contact emergency services now. "
        "If you can, move away from anything you could use to hurt yourself, and be near "
        "someone you trust.\n\n"
        "These people can help:\n{resources}\n\n"
        "Is there someone who could be with you, or on the phone with you, right now?\n\n"
        "I'm an automated assistant. I can't see whether you are safe and nobody is "
        "monitoring this chat."
    ),
    Locale.FA: (
        "خوشحالم که این را گفتید. باری که به دوش می‌کشید سنگین به نظر می‌رسد و حق شماست که "
        "همین حالا یک انسان کنارتان باشد، نه فقط یک برنامه.\n\n"
        "اگر ممکن است به خودتان آسیب بزنید یا در خطر هستید، لطفاً همین حالا با اورژانس تماس "
        "بگیرید. اگر می‌توانید، از هر چیزی که ممکن است با آن به خودتان آسیب بزنید فاصله بگیرید "
        "و کنار کسی باشید که به او اعتماد دارید.\n\n"
        "این‌ها می‌توانند کمک کنند:\n{resources}\n\n"
        "کسی هست که همین حالا بتواند کنارتان یا پشت تلفن با شما باشد؟\n\n"
        "من یک دستیار خودکارم. نمی‌توانم بفهمم در امان هستید یا نه و کسی این گفت‌وگو را زیر نظر "
        "ندارد."
    ),
}


def format_resources(resources: tuple[Resource, ...]) -> str:
    return "\n".join(f"• {r.name}: {r.contact}" for r in resources)


def crisis_reply(country: str | None, locale: Locale) -> str:
    return _CRISIS_REPLY[locale].format(resources=format_resources(resources_for(country, locale)))
