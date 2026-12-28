"""VDOT and the realistic chrono (AD-13, FR-4, AR37).

VDOT only serves the chrono alert and the realistic chrono; it sets no other pace
(AD-8). Daniels-Gilbert equations, speed in m/min and time in minutes.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from running.domain.pace_threshold import Effort
from running.domain.parameters import Parameters

LIMITS = (
    "La VDOT compare des performances entre distances ; elle ne tient compte ni du "
    "volume d'entraînement ni du dénivelé, et se trompe davantage sur les longues "
    "distances."
)


def vdot(distance_m: float, time_s: float) -> float:
    minutes = time_s / 60
    speed = distance_m / minutes
    vo2 = -4.60 + 0.182258 * speed + 0.000104 * speed**2
    share = (
        0.8
        + 0.1894393 * math.exp(-0.012778 * minutes)
        + 0.2989558 * math.exp(-0.1932605 * minutes)
    )
    return vo2 / share


def time_for(distance_m: float, target_vdot: float) -> int:
    """The time at which `distance_m` gives `target_vdot`, to the second."""
    low, high = 60.0, 60.0 * 60 * 24
    for _ in range(80):
        middle = (low + high) / 2
        if vdot(distance_m, middle) > target_vdot:
            low = middle  # too fast: more time
        else:
            high = middle
    return round((low + high) / 2)


@dataclass(frozen=True)
class ChronoCheck:
    """`realistic_s` is None when the chrono is within reach or no record exists."""

    required: float
    current: float | None
    record: Effort | None
    realistic_s: int | None
    reason: str | None

    @property
    def alert(self) -> bool:
        return self.realistic_s is not None


def check_chrono(
    distance_m: int,
    time_s: int,
    today: date,
    target_day: date,
    efforts: Sequence[Effort],
    p: Parameters,
) -> ChronoCheck:
    """Alert when the VDOT the chrono needs is above the current VDOT plus
    min(weeks ÷ 5 ; 4). Exactly at the limit: no alert (story 3.6)."""
    required = vdot(distance_m, time_s)
    since = today - timedelta(days=p.chrono_record_days)
    recent = [e for e in efforts if e.day >= since]
    if not recent:
        return ChronoCheck(required, None, None, None, None)
    record = max(recent, key=lambda e: vdot(e.distance_m, e.time_s))
    current = vdot(record.distance_m, record.time_s)
    weeks = (target_day - today).days / 7
    reachable = current + min(weeks / p.chrono_weeks_per_point, p.chrono_max_gain)
    if required <= reachable + 1e-9:
        return ChronoCheck(required, current, record, None, None)
    realistic = time_for(distance_m, reachable)
    reason = (
        f"Ton meilleur effort récent, {_km(record.distance_m)} en "
        f"{_clock(record.time_s)}, donne une VDOT de {current:.1f}. En "
        f"{weeks:.0f} semaines, on peut viser {reachable:.1f} ; ton chrono en "
        f"demande {required:.1f}."
    )
    return ChronoCheck(required, current, record, realistic, reason)


def _km(metres: int) -> str:
    return f"{metres / 1000:.1f}".replace(".", ",").removesuffix(",0") + " km"


def _clock(seconds: int) -> str:
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h} h {m:02d}" if h else f"{m}:{s:02d}"
