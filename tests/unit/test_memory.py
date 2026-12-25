import pytest

from backend.modules.memory import parse_suggestions


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("Here:\n- Likes tea\n* Likes tea\n2) Wants a new job\n- \nBye", None),
        ("NONE", []),
        ("- Nothing to remember here.\n- NONE", []),
        ("I could not find anything.", []),
        ("- " + "x" * 501, []),
    ],
)
def test_only_usable_list_items_are_kept(reply: str, expected: list[str] | None) -> None:
    wanted = ["Likes tea", "Wants a new job"] if expected is None else expected
    assert parse_suggestions(reply) == wanted


def test_the_number_of_suggestions_is_limited() -> None:
    assert len(parse_suggestions("\n".join(f"- fact {i}" for i in range(20)))) == 5
