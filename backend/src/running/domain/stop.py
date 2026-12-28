"""After 14 days without running, no Plan yet (FR-24, AR54, story 3.8).

The Mode Reprise arrives later; until then a generation is refused during a stop of
14 days or more, and for 14 days after the first run that ends it.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from running.domain.parameters import Parameters


@dataclass(frozen=True)
class StopCheck:
    allowed: bool
    available_on: date | None = None  # when a generation becomes possible again
    message: str | None = None


def check_stop(run_days: Iterable[date], today: date, p: Parameters) -> StopCheck:
    days = sorted({d for d in run_days if d <= today})
    gap = timedelta(days=p.stop_days)
    if not days or today - days[-1] >= gap:
        return StopCheck(
            False,
            None,
            f"Aucune course depuis au moins {p.stop_days} jours : reprends d'abord, "
            f"un plan sera possible {p.stop_days} jours après ta première course.",
        )
    # The last stop of 14 days or more, and the run that ended it.
    for earlier, later in zip(reversed(days[:-1]), reversed(days[1:]), strict=True):
        if later - earlier >= gap:
            available = later + gap
            if today < available:
                return StopCheck(
                    False,
                    available,
                    f"Tu reprends après un arrêt : un plan sera possible à partir "
                    f"du {available:%d/%m}, {p.stop_days} jours après ta première "
                    "course.",
                )
            break
    return StopCheck(True)
