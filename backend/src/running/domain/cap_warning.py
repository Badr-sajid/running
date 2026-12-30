"""⚠️ A Séance grown too long (FR18, story 4.10): a warning, never a change.

After a missed long run, a Séance of the next days may pass the per-run cap
(`run_cap_pct`) of the longest run done or Séance to come in the 30 days before
it (AD-12). The warning is computed from the current state, so it goes away by
itself once the Séance fits again. The Épreuve is never checked, nor counted as
a reference."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from running.domain.guards import km
from running.domain.parameters import Parameters
from running.domain.session import SessionType


@dataclass(frozen=True)
class Reference:
    day: date
    distance_m: int
    hidden: bool = False  # a run waiting for its Ressenti: its figure is not shown


@dataclass(frozen=True)
class Upcoming:
    id: UUID
    day: date
    kind: SessionType
    distance_m: int


def cap_warnings(
    done: Sequence[Reference],
    upcoming: Sequence[Upcoming],
    today: date,
    p: Parameters,
) -> dict[UUID, str]:
    references = list(done) + [
        Reference(s.day, s.distance_m)
        for s in upcoming
        if s.kind is not SessionType.RACE
    ]
    horizon = today + timedelta(days=p.cap_horizon_days)
    out: dict[UUID, str] = {}
    for s in upcoming:
        if s.kind is SessionType.RACE or not today <= s.day < horizon:
            continue
        start = s.day - timedelta(days=p.run_cap_window_days)
        window = [r for r in references if start <= r.day < s.day]
        if not window:
            continue  # no reference: the generation guard says so, not this warning
        longest = max(r.distance_m for r in window)
        # Integers on purpose: exactly the cap passes, one metre more does not.
        if s.distance_m * 100 <= longest * p.run_cap_pct:
            continue
        if any(r.hidden and r.distance_m == longest for r in window):
            out[s.id] = (
                f"Plus de {p.run_cap_pct} % de ta plus longue course des"
                f" {p.run_cap_window_days} jours d'avant."
            )
            continue
        gain = round(100 * s.distance_m / longest - 100)
        out[s.id] = (
            f"{km(s.distance_m)} : +{gain} % sur ta plus longue course récente"
            f" ({km(longest * p.run_cap_pct // 100)} au plus)."
        )
    return out


def caps(
    done: Sequence[Reference],
    upcoming: Sequence[Upcoming],
    today: date,
    p: Parameters,
    kept: frozenset[UUID] = frozenset(),
) -> dict[UUID, int]:
    """Story 6.6 (FR18): each Séance to come above the cap of its 30 days is brought
    to it, in date order; a Séance brought down is the reference of the next ones.
    The Épreuve is never reduced; a Séance whose reduction was refused (`kept`)
    keeps its distance. Returns the cap of each Séance to reduce, in metres."""
    distance = {s.id: s.distance_m for s in upcoming}
    out: dict[UUID, int] = {}
    for s in sorted(upcoming, key=lambda s: s.day):
        if s.kind is SessionType.RACE or s.day < today:
            continue
        start = s.day - timedelta(days=p.run_cap_window_days)
        window = [r.distance_m for r in done if start <= r.day < s.day] + [
            distance[u.id]
            for u in upcoming
            if u.kind is not SessionType.RACE and start <= u.day < s.day
        ]
        if not window:
            continue
        cap = max(window) * p.run_cap_pct // 100
        if distance[s.id] > cap and s.id not in kept:
            out[s.id] = cap
            distance[s.id] = cap
    return out
