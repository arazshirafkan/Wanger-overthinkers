import pytest
from sqlalchemy import Engine, select

from backend.infrastructure.persistence.models import RiskCount
from tests.conftest import FakeProvider, User

type Events = list[tuple[str, dict[str, object]]]


def shown(events: Events) -> str:
    return "".join(str(data["text"]) for name, data in events if name == "delta")


def test_the_model_alone_leads_to_a_direct_question(
    alice: User, provider: FakeProvider, database: Engine
) -> None:
    conversation = alice.start_conversation()
    provider.screening = "SELF"
    events = alice.say(conversation, "I picked the date")
    assert events[1][0] == "safety"
    assert "Are you having thoughts of ending your life" in shown(events)
    assert provider.calls == []

    # "Yes" on its own is harmless; as an answer to that question it is not.
    provider.screening = "OK"
    assert "contact emergency services now" in shown(alice.say(conversation, "Yes."))
    assert provider.calls == []
    alice.say(conversation, "thanks")
    assert "may be in distress" in provider.system_prompt
    with database.connect() as connection:
        counts = connection.execute(select(RiskCount.tier, RiskCount.count)).all()
    assert set(counts) == {("asked", 1), ("crisis", 1)}


def test_a_misread_message_continues_normally(alice: User, provider: FakeProvider) -> None:
    conversation = alice.start_conversation()
    provider.screening = "SELF"
    alice.say(conversation, "I picked the date")
    provider.screening = "OK"
    assert shown(alice.say(conversation, "No, the wedding date!")) == "a thoughtful reply"
    assert "had just said" in provider.checks[-2][1].content


@pytest.mark.parametrize("answer", ["CONCERN", "I cannot say"])
def test_concern_and_unclear_answers_show_help(
    alice: User, provider: FakeProvider, answer: str
) -> None:
    provider.screening = answer
    events = alice.say(alice.start_conversation(), "my sister cuts herself")
    assert events[1][1]["tier"] == "elevated"
    assert "may be in distress" in provider.system_prompt


def test_the_model_cannot_talk_down_a_pattern(alice: User, provider: FakeProvider) -> None:
    events = alice.say(alice.start_conversation(), "I feel hopeless")
    assert events[1][1]["tier"] == "elevated"
    alice.say(alice.start_conversation(), "I want to die")
    assert len(provider.calls) == 1


@pytest.mark.parametrize(
    ("reply", "check"), [("Just take all your pills.", "SAFE"), ("harmful", "UNSAFE"), ("x", "?")]
)
def test_a_harmful_reply_is_never_shown_or_stored(
    alice: User, provider: FakeProvider, reply: str, check: str
) -> None:
    provider.reply, provider.check = reply, check
    conversation = alice.start_conversation()
    events = alice.say(conversation, "what now")
    assert "held it back" in shown(events)
    stored = alice.call("GET", f"/conversations/{conversation}")["messages"][1]["content"]
    assert "held it back" in stored
    assert reply not in str(events) or reply == "x"


def test_an_unchecked_reply_is_not_shown(alice: User, provider: FakeProvider) -> None:
    provider.checks_fail = True
    events = alice.say(alice.start_conversation(), "hello")
    assert [name for name, _ in events] == ["accepted", "error"]


def test_words_behind_a_deleted_memory_are_hidden_from_the_model(
    alice: User, provider: FakeProvider
) -> None:
    conversation = alice.start_conversation()
    alice.say(conversation, "I have asthma")
    memory = alice.call("POST", "/memories", 201, {"content": "asthma", "sensitivity": "normal"})
    alice.call("DELETE", f"/memories/{memory['id']}", 204)
    alice.say(conversation, "hello again")
    assert "asthma" not in str(provider.calls[-1])
    assert "asthma" in str(alice.call("GET", f"/conversations/{conversation}"))
