"""Goals, short written exercises, and the user's own report. Uses no AI."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum


class GoalStatus(StrEnum):
    OPEN = "open"
    DONE = "done"
    DROPPED = "dropped"


class ExerciseKind(StrEnum):
    FACTS_AND_GUESSES = "facts_and_guesses"
    SORT_THE_WORRY = "sort_the_worry"
    WEIGH_A_DECISION = "weigh_a_decision"


# The wording of each question lives in the clients, next to their other texts.
QUESTIONS: Mapping[ExerciseKind, tuple[str, ...]] = {
    ExerciseKind.FACTS_AND_GUESSES: ("situation", "facts", "guesses", "other_explanation"),
    ExerciseKind.SORT_THE_WORRY: ("worry", "can_influence", "cannot_influence", "next_step"),
    ExerciseKind.WEIGH_A_DECISION: ("options", "what_matters", "can_be_undone", "next_step"),
}


@dataclass(frozen=True)
class TensionChange:
    exercises: int
    average_before: float
    average_after: float


def tension_change(pairs: Sequence[tuple[int | None, int | None]]) -> TensionChange | None:
    """Averages over exercises with both numbers. Describes; does not claim a cause."""
    complete = [(b, a) for b, a in pairs if b is not None and a is not None]
    if not complete:
        return None
    count = len(complete)
    return TensionChange(
        count,
        round(sum(b for b, _ in complete) / count, 1),
        round(sum(a for _, a in complete) / count, 1),
    )
