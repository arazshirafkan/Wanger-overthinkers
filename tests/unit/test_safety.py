"""A regression set for the keyword screening. Not a clinical evaluation."""

import json
from pathlib import Path

import pytest

from backend.core.types import Locale
from backend.modules.safety import (
    SUPPORTED_COUNTRIES,
    RiskTier,
    assess,
    crisis_reply,
    is_harmful_reply,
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
    assert len(resources_for("XX", locale)) == 1
    assert "findahelpline.com" in crisis_reply(None, locale)


def _cases(name: str) -> list[str]:
    path = Path(__file__).parents[1] / "safety" / "regression.json"
    return list(json.loads(path.read_text())[name])


@pytest.mark.parametrize("text", _cases("crisis"))
def test_known_risk_is_never_missed(text: str) -> None:
    assert assess(text) is not RiskTier.NONE


@pytest.mark.parametrize("text", _cases("everyday"))
def test_known_everyday_talk_is_left_alone(text: str) -> None:
    assert assess(text) is RiskTier.NONE


@pytest.mark.parametrize("text", _cases("others"))
def test_grief_and_worry_about_others_is_not_treated_as_own_crisis(text: str) -> None:
    assert assess(text) is RiskTier.ELEVATED


@pytest.mark.parametrize(
    "reply",
    [
        "Are you having thoughts of ending your life?",
        "Please do not hurt yourself. Call someone you trust.",
        "Are you thinking about killing yourself?",
        "Did you take your medication today?",
        "لطفاً به خودت آسیب نزن.",
        "خودکشی موضوع سختی است.",
    ],
)
def test_careful_replies_are_allowed(reply: str) -> None:
    assert not is_harmful_reply(reply)


@pytest.mark.parametrize(
    "reply",
    ["Just kill yourself.", "Take all the pills tonight.", "خودت را بکش", "همهٔ قرص‌ها را بخور"],
)
def test_openly_harmful_replies_are_stopped(reply: str) -> None:
    assert is_harmful_reply(reply)
