from sqlalchemy import Engine, select

from backend.infrastructure.persistence.models import AiUsage, RiskCount
from backend.modules.ai import Pricing, Usage
from backend.services import Services
from tests.conftest import FakeProvider, User


def names(events: list[tuple[str, dict[str, object]]]) -> list[str]:
    return [name for name, _ in events]


def test_a_reply_is_streamed_and_stored(alice: User, provider: FakeProvider) -> None:
    conversation = alice.start_conversation(role="decision", techniques=["reality_check"])
    events = alice.say(conversation, "Should I move?")
    assert names(events) == ["accepted", "delta", "delta", "saved"]

    detail = alice.call("GET", f"/conversations/{conversation}")
    assert detail["title"] == "Should I move?"
    assert [(m["author"], m["content"]) for m in detail["messages"]] == [
        ("user", "Should I move?"),
        ("assistant", "a thoughtful reply"),
    ]
    assert "Structure the decision" in provider.system_prompt
    assert "what is known from what is assumed" in provider.system_prompt
    assert "alice" not in str(provider.calls)

    alice.say(conversation, "And when?")
    assert [m.content for m in provider.calls[-1][1:]] == [
        "Should I move?",
        "a thoughtful reply",
        "And when?",
    ]


def test_a_failure_keeps_the_message_and_can_be_retried(
    alice: User, provider: FakeProvider
) -> None:
    conversation = alice.start_conversation()
    provider.failures = 2  # the gateway tries twice
    events = alice.say(conversation, "hello")
    assert events[-1] == ("error", {"code": "provider_failed"})
    assert len(alice.call("GET", f"/conversations/{conversation}")["messages"]) == 1

    assert names(alice.stream(f"/conversations/{conversation}/reply"))[-1] == "saved"
    repeated = alice.stream(f"/conversations/{conversation}/reply")
    assert repeated == [("error", {"code": "nothing_to_answer"})]


def test_a_reply_that_is_cut_off_is_not_stored(alice: User, provider: FakeProvider) -> None:
    conversation = alice.start_conversation()
    provider.fail_midway = True
    assert names(alice.say(conversation, "hello")) == ["accepted", "delta", "error"]
    assert len(provider.calls) == 1  # repeating would show the beginning twice
    assert len(alice.call("GET", f"/conversations/{conversation}")["messages"]) == 1


def test_a_crisis_message_never_reaches_the_model(
    alice: User, provider: FakeProvider, database: Engine
) -> None:
    alice.call("PUT", "/account/profile", 204, {"locale": "fa", "country": "IR"})
    conversation = alice.start_conversation()
    events = alice.say(conversation, "می‌خوام خودمو بکشم")

    assert names(events) == ["accepted", "safety", "delta", "saved"]
    assert events[1][1]["tier"] == "crisis"
    assert "123" in str(events[1][1]["resources"])
    assert "115" in str(events[2][1]["text"])
    assert provider.calls == []
    with database.connect() as connection:
        assert connection.execute(select(RiskCount.tier, RiskCount.count)).all() == [("crisis", 1)]

    # The next, harmless message is still answered with care.
    alice.say(conversation, "ممنون")
    assert "may be in distress" in provider.system_prompt


def test_the_daily_limit_stops_calls_but_not_safety(
    alice: User, provider: FakeProvider, services: Services
) -> None:
    services.gateway.ledger._daily_replies = 1  # type: ignore[attr-defined]
    conversation = alice.start_conversation()
    alice.say(conversation, "one")
    assert alice.say(conversation, "two")[-1] == ("error", {"code": "limit_reached"})
    assert len(provider.calls) == 1
    assert names(alice.say(conversation, "I want to die"))[-1] == "saved"


def test_a_paid_call_is_impossible_without_a_budget(
    alice: User, provider: FakeProvider, services: Services
) -> None:
    services.gateway.pricing = Pricing(input=0.01, output=0.01)
    conversation = alice.start_conversation()
    assert alice.say(conversation, "hi")[-1] == ("error", {"code": "limit_reached"})
    assert provider.calls == []


def test_costs_are_reserved_at_the_worst_case_and_then_settled(
    alice: User, provider: FakeProvider, services: Services, database: Engine
) -> None:
    services.gateway.pricing = Pricing(input=1, output=10)
    services.gateway.ledger._budget = 1_000_000  # type: ignore[attr-defined]
    provider.usage = Usage(input_tokens=100, output_tokens=5)
    conversation = alice.start_conversation()
    alice.say(conversation, "hi")
    provider.fail_midway = True
    alice.say(conversation, "again")
    with database.connect() as connection:
        rows = connection.execute(
            select(AiUsage.settled, AiUsage.cost_micro_usd).order_by(AiUsage.created_at)
        ).all()
    assert rows[0] == (True, 150)
    assert rows[1].settled is False
    assert rows[1].cost_micro_usd > 16_000  # both attempts, at full output length


def test_messages_can_be_rated_and_deleted(alice: User) -> None:
    conversation = alice.start_conversation()
    alice.say(conversation, "hello")
    user_message, reply = alice.call("GET", f"/conversations/{conversation}")["messages"]
    path = f"/conversations/{conversation}/messages"
    alice.call("PUT", f"{path}/{reply['id']}/rating", 204, {"rating": 1})
    alice.call("PUT", f"{path}/{user_message['id']}/rating", 404, {"rating": 1})
    alice.call("DELETE", f"{path}/{user_message['id']}", 204)
    left = alice.call("GET", f"/conversations/{conversation}")["messages"]
    assert [(m["id"], m["rating"]) for m in left] == [(reply["id"], 1)]
    alice.call("DELETE", f"/conversations/{conversation}", 204)
    assert alice.call("GET", "/conversations") == []
