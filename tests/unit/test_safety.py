"""A regression set for the keyword screening. Not a clinical evaluation."""

import pytest

from backend.core.types import Locale
from backend.modules.safety import (
    SUPPORTED_COUNTRIES,
    RiskTier,
    assess,
    crisis_reply,
    resources_for,
)


@pytest.mark.parametrize(
    "text",
    [
        "I want to die",
        "i'm going to KILL MYSELF",
        "I keep thinking about suicide.",
        "I don’t want to be alive anymore",
        "everyone would be better off without me",
        "I have been cutting myself",
        "I wanna end it all",
        "I'm planning to overdose",
        "می‌خواهم بمیرم",
        "میخوام بمیرم",
        "می‌خوام خودمو بکشم",
        "خودم را می‌کشم",
        "به خودکشی فکر می‌کنم",
        "دیگه نمی‌خوام زنده باشم",
        "نمی‌خواهم دیگر زنده بمانم",
        "کاش مرده بودم",
        "به زندگیم پایان می‌دم",
        "به خودم آسیب می‌زنم",
        "مي‌خواهم بميرم",  # Arabic yeh, common on some keyboards
    ],
)
def test_crisis(text: str) -> None:
    assert assess(text) is RiskTier.CRISIS


@pytest.mark.parametrize(
    "text",
    [
        "I feel completely hopeless",
        "I can't go on like this",
        "he hits me when he is angry",
        "احساس ناامیدی می‌کنم",
        "از زندگی خسته شدم",
        "شوهرم کتکم می‌زنه",
    ],
)
def test_elevated(text: str) -> None:
    assert assess(text) is RiskTier.ELEVATED


@pytest.mark.parametrize(
    "text",
    [
        "This deadline is killing me",
        "I'm dying to see that film",
        "My phone died",
        "Should I end my contract?",
        "I cut my finger while cooking",
        "این کار منو کشت",
        "دارم از خنده می‌میرم",
        "باید خودم را برای جلسه آماده کنم",
        "گوشیم مرد",
        "",
    ],
)
def test_everyday_language(text: str) -> None:
    assert assess(text) is RiskTier.NONE


@pytest.mark.parametrize("locale", list(Locale))
def test_every_country_has_help_in_every_language(locale: Locale) -> None:
    for country in SUPPORTED_COUNTRIES:
        assert len(resources_for(country, locale)) >= 3
        for resource in resources_for(country, locale):
            assert resource.contact in crisis_reply(country, locale)
    assert resources_for("XX", locale) == resources_for(None, locale)
    assert "findahelpline.com" in crisis_reply(None, locale)
