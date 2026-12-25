from backend.core.types import Locale
from tests.conftest import FakeProvider, User


def test_goals_are_shared_only_when_chosen(alice: User, provider: FakeProvider) -> None:
    goal = {"title": "Sleep earlier", "next_step": "No phone after ten"}
    path = f"/goals/{alice.call('POST', '/goals', 201, goal)['id']}"
    alice.say(alice.start_conversation(), "hello")
    assert "Sleep earlier" not in provider.system_prompt

    alice.call("PUT", path, 200, goal | {"share_with_assistant": True})
    alice.say(alice.start_conversation(), "hello")
    assert "(goal) Sleep earlier; next step: No phone after ten" in provider.system_prompt

    assert alice.call("PUT", path, 200, goal | {"status": "done"})["finished_at"]
    assert alice.call("PUT", path, 200, goal | {"status": "open"})["finished_at"] is None
    alice.call("DELETE", path, 204)
    assert alice.call("GET", "/goals") == []


def test_exercises_and_the_report(alice: User) -> None:
    exercise = {"kind": "facts_and_guesses", "answers": {"facts": "She did not call"}}
    tension = {"tension_before": 8, "tension_after": 5}
    saved = alice.call("POST", "/exercises", 201, exercise | tension)
    alice.call("POST", "/exercises", 201, exercise)
    alice.call("POST", "/exercises", 422, exercise | {"answers": {"unknown": "x"}})
    alice.call("POST", "/exercises", 422, exercise | {"answers": {"facts": " "}})
    alice.call("POST", "/exercises", 422, exercise | {"tension_before": 11})
    assert len(alice.call("GET", "/exercises")) == 2

    report = alice.call("GET", "/report")
    assert report["exercises"] == 2
    assert report["tension"] == {"exercises": 1, "average_before": 8.0, "average_after": 5.0}
    alice.call("DELETE", f"/exercises/{saved['id']}", 204)
    assert alice.call("GET", "/report")["tension"] is None


def test_risk_in_a_form_shows_help(alice: User) -> None:
    calm = alice.call("POST", "/goals", 201, {"title": "Read more"})
    assert calm["resources"] == []
    risky = {"kind": "sort_the_worry", "answers": {"worry": "I want to die"}}
    assert alice.call("POST", "/exercises", 201, risky)["resources"]


def test_first_run_choices_become_the_defaults(alice: User) -> None:
    account = alice.call("GET", "/account")
    assert not account["onboarded"]
    style = {"role": "worry", "techniques": ["action"]}
    alice.call("PUT", "/account/style", 204, style)
    account = alice.call("GET", "/account")
    assert account["onboarded"]
    assert account["default_style"] == style
    created = alice.call("POST", "/conversations", 201, {})
    assert {key: created[key] for key in style} == style


def test_a_checkin_survives_a_reload_until_answered(alice: User, provider: FakeProvider) -> None:
    assert alice.call("POST", "/companion/check-in")["conversation_id"] is None
    hours = {"enabled": True, "from_hour": 0, "to_hour": 24}
    alice.call("PUT", "/companion", 204, alice.call("GET", "/companion") | hours)
    first = alice.call("POST", "/companion/check-in")["conversation_id"]
    assert alice.call("POST", "/companion/check-in")["conversation_id"] == first
    question = alice.call("GET", f"/conversations/{first}")["messages"][0]["content"]
    alice.say(first, "My job")
    assert provider.calls[-1][1].content == question
    assert alice.call("POST", "/companion/check-in")["conversation_id"] is None


def test_help_lines_without_a_country(alice: User) -> None:
    fa = alice.call("GET", f"/resources?locale={Locale.FA}")
    assert {"123", "115"} <= {r["contact"] for r in fa}
    assert len(alice.call("GET", "/resources?locale=en")) == 1
