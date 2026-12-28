"""État du jour (FR15): the Conformité and the Ressenti read together.

A fact for the AI, never a change to the Plan. The labels are provisional (UX)."""

from dataclasses import dataclass

from running.domain.compliance import Compliance, Status
from running.domain.feeling import Feeling

LABELS: dict[tuple[bool, Feeling], str] = {
    (True, Feeling.EASY): "marge, en progrès",
    (True, Feeling.NORMAL): "dans le Plan",
    (True, Feeling.HARD): "à la limite, à surveiller",
    (False, Feeling.EASY): "Séance mal calibrée ou trop prudente",
    (False, Feeling.NORMAL): "exécution à revoir",
    (False, Feeling.HARD): "fatigue probable",
}
WORDS = {Feeling.EASY: "facile", Feeling.NORMAL: "normal", Feeling.HARD: "dur"}


@dataclass(frozen=True)
class StateOfDay:
    feeling: Feeling
    respected: bool | None  # None: no Conformité to compare (« Ressenti seul »)
    label: str


def state_of_day(feeling: Feeling, compliance: Compliance | None) -> StateOfDay:
    if (
        compliance is None
        or compliance.status is not Status.EVALUATED
        or compliance.respected is None
    ):
        return StateOfDay(feeling, None, f"{WORDS[feeling]} · non comparé au plan")
    return StateOfDay(
        feeling, compliance.respected, LABELS[(compliance.respected, feeling)]
    )
