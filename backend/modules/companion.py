"""Active Companion: opt-in check-ins inside hours the user chose. Uses no AI."""

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo, available_timezones

from backend.core.types import Locale


@dataclass(frozen=True)
class CompanionSettings:
    enabled: bool = False
    telegram: bool = False
    every_days: int = 1
    from_hour: int = 9
    to_hour: int = 21
    timezone: str = "UTC"


def is_valid_timezone(name: str) -> bool:
    return name in available_timezones()


def is_due(settings: CompanionSettings, last_checkin_at: datetime | None, now: datetime) -> bool:
    if not settings.enabled:
        return False
    zone = ZoneInfo(settings.timezone)
    local = now.astimezone(zone)
    if not settings.from_hour <= local.hour < settings.to_hour:
        return False
    if last_checkin_at is None:
        return True
    return (local.date() - last_checkin_at.astimezone(zone).date()).days >= settings.every_days


_CHECKINS = {
    Locale.EN: (
        "Checking in, as you asked. What is taking up the most space in your mind today?",
        "Checking in, as you asked. Is there one small step you would like to take today?",
        "Checking in, as you asked. What is one thing you know for sure right now?",
    ),
    Locale.FA: (
        "همان‌طور که خواسته بودید سر زدم. امروز چه چیزی بیشتر از همه ذهنتان را مشغول کرده؟",
        "همان‌طور که خواسته بودید سر زدم. امروز دوست دارید چه قدم کوچکی بردارید؟",
        "همان‌طور که خواسته بودید سر زدم. الان از چه چیزی کاملاً مطمئن هستید؟",
    ),
}


def checkin_text(locale: Locale, now: datetime) -> str:
    choices = _CHECKINS[locale]
    return choices[now.toordinal() % len(choices)]
