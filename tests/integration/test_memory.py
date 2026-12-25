from datetime import datetime, timedelta

from sqlalchemy import Engine, text

from tests.conftest import FakeProvider, User

SENSITIVE = {"content": "lives with asthma", "sensitivity": "sensitive"} | {
    "sensitive_category": "health"
}


def prompt_after(alice: User, provider: FakeProvider, conversation: str | None = None) -> str:
    alice.say(conversation or alice.start_conversation(), "hello")
    return provider.system_prompt


def test_memories_reach_the_model_until_paused_expired_or_deleted(
    alice: User, provider: FakeProvider, now: datetime
) -> None:
    fields = {"content": "prefers tea", "sensitivity": "normal"}
    memory = alice.call("POST", "/memories", 201, fields)
    assert "prefers tea" in prompt_after(alice, provider)

    path = f"/memories/{memory['id']}"
    alice.call("PUT", path, 200, fields | {"paused": True})
    assert "prefers tea" not in prompt_after(alice, provider)

    expired = (now - timedelta(minutes=1)).isoformat()
    alice.call("PUT", path, 200, fields | {"expires_at": expired})
    assert "prefers tea" not in prompt_after(alice, provider)
    assert alice.call("GET", "/memories")[0]["status"] == "expired"

    alice.call("PUT", path, 200, fields | {"content": "prefers coffee"})
    prompt = prompt_after(alice, provider)
    assert "prefers coffee" in prompt
    assert "prefers tea" not in prompt

    alice.call("DELETE", path, 204)
    assert "prefers coffee" not in prompt_after(alice, provider)
    assert alice.call("GET", "/memories") == []


def test_sensitive_memory_follows_consent(alice: User, provider: FakeProvider) -> None:
    alice.call("POST", "/memories", 409, SENSITIVE)
    alice.call("PUT", "/consents/finances", 204, {"granted": True})
    alice.call("POST", "/memories", 409, SENSITIVE)  # consent is per category

    alice.call("PUT", "/consents/health", 204, {"granted": True})
    memory = alice.call("POST", "/memories", 201, SENSITIVE)
    assert "asthma" in prompt_after(alice, provider)

    alice.call("PUT", "/consents/health", 204, {"granted": False})
    assert "asthma" not in prompt_after(alice, provider)
    assert alice.call("GET", "/memories")[0]["status"] == "consent_withdrawn"
    alice.call("PUT", f"/memories/{memory['id']}", 409, SENSITIVE)

    # Consenting again does not silently bring old memories back.
    alice.call("PUT", "/consents/health", 204, {"granted": True})
    assert "asthma" not in prompt_after(alice, provider)
    alice.call("PUT", f"/memories/{memory['id']}", 200, SENSITIVE)
    assert "asthma" in prompt_after(alice, provider)


def test_sensitivity_must_be_stated(alice: User) -> None:
    alice.call("POST", "/memories", 422, {"content": "x"})
    alice.call("POST", "/memories", 422, {"content": "x", "sensitivity": "sensitive"})


def test_a_guess_is_labelled_until_the_user_confirms_it(
    alice: User, provider: FakeProvider
) -> None:
    guess = {"content": "worries on Sundays", "sensitivity": "normal", "kind": "hypothesis"}
    memory = alice.call("POST", "/memories", 201, guess)
    assert memory["confidence"] == "low"
    assert "(unconfirmed guess) worries on Sundays" in prompt_after(alice, provider)
    alice.call("POST", f"/memories/{memory['id']}/confirm")
    assert "(unconfirmed guess)" not in prompt_after(alice, provider)


def test_scope_and_source(alice: User, provider: FakeProvider) -> None:
    here, elsewhere = alice.start_conversation(), alice.start_conversation()
    alice.say(here, "hello")
    message = alice.call("GET", f"/conversations/{here}")["messages"][0]
    memory = {
        "content": "local note",
        "sensitivity": "normal",
        "source_conversation_id": here,
        "source_message_id": message["id"],
        "only_this_conversation": True,
    }
    alice.call("POST", "/memories", 201, memory)
    assert "local note" in prompt_after(alice, provider, here)
    assert "local note" not in prompt_after(alice, provider, elsewhere)

    alice.call("DELETE", f"/conversations/{here}/messages/{message['id']}", 204)
    assert alice.call("GET", "/memories") == []


def test_suggestions_are_not_stored_and_never_rebuild_deleted_memories(
    alice: User, provider: FakeProvider
) -> None:
    conversation = alice.start_conversation()
    alice.say(conversation, "I prefer tea")
    provider.reply = "Sure, here you go:\n- Prefers tea\n- Prefers tea\n- \nBye"
    path = f"/conversations/{conversation}/memory-suggestions"
    assert alice.call("POST", path) == {"suggestions": ["Prefers tea"]}
    assert alice.call("GET", "/memories") == []

    memory = alice.call("POST", "/memories", 201, {"content": "x", "sensitivity": "normal"})
    alice.call("DELETE", f"/memories/{memory['id']}", 204)
    calls = len(provider.calls)
    assert alice.call("POST", path) == {"suggestions": []}
    assert len(provider.calls) == calls


def test_the_application_cannot_rewrite_consent_history(database: Engine) -> None:
    with database.connect() as connection:
        for privilege, expected in {"INSERT": True, "UPDATE": False, "DELETE": False}.items():
            query = text("SELECT has_table_privilege('wanger_app', 'consents', :privilege)")
            assert connection.scalar(query, {"privilege": privilege}) is expected
