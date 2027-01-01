"""The taper before an Épreuve (story 5.2, FR5, AR35).

Its length comes from a parameter by distance range, never from a rule of its own
for the marathon. Over the taper, the weekly volume drops by `taper_drop_pct` from
the last normal week before it; the frequency and the quality Séances stay. The
taper weeks are out of the intensity band and of the light-week rhythm.
"""

from collections.abc import Sequence
from datetime import date, timedelta

from running.domain.guards import (
    DoneRun,
    Guard,
    PlannedSession,
    Violation,
    km,
    light_weeks,
    monday,
    weekly_volumes,
)
from running.domain.parameters import Parameters
from running.domain.session import SessionType

QUALITY = frozenset(
    {
        SessionType.TEMPO,
        SessionType.THRESHOLD,
        SessionType.INTERVAL,
        SessionType.RACE_PACE,
        SessionType.HILLS,
    }
)


def taper_weeks(distance_m: int, p: Parameters) -> int:
    for longest, weeks in p.taper_weeks_by_distance:
        if distance_m <= longest:
            return weeks
    return p.taper_weeks_by_distance[-1][1]


def taper_from(race_day: date, distance_m: int, p: Parameters) -> date:
    """The Monday the taper starts: the race week is its last week."""
    return monday(race_day) - timedelta(weeks=taper_weeks(distance_m, p) - 1)


def check_taper(
    done: Sequence[DoneRun],
    planned: Sequence[PlannedSession],
    race_day: date,
    distance_m: int,
    p: Parameters,
) -> list[Violation]:
    start = taper_from(race_day, distance_m, p)
    taper = [start + timedelta(weeks=k) for k in range(taper_weeks(distance_m, p))]
    others = [s for s in planned if s.kind is not SessionType.RACE]
    volumes = weekly_volumes(done, others)
    before = {w: v for w, v in volumes.items() if w < start}
    light = light_weeks(before, p)
    normal = [w for w in sorted(before) if w not in light and before[w] > 0]
    if not normal:
        return []  # nothing to taper from
    reference_week = normal[-1]
    reference = before[reference_week]
    low, high = p.taper_drop_pct
    out = []
    mean = sum(volumes.get(w, 0) for w in taper) / len(taper)
    drop = round(100 - 100 * mean / reference)
    if not low <= drop <= high:
        most = reference * (100 - low) // 100
        least = reference * (100 - high) // 100
        out.append(
            Violation(
                Guard.TAPER,
                f"Affûtage à partir du {start:%d/%m} : volume en baisse de {drop} % "
                f"au lieu de {low} à {high} % (entre {km(least)} et {km(most)} par "
                "semaine en moyenne).",
                start,
            )
        )

    def week_of(w: date) -> list[PlannedSession]:
        return [s for s in planned if monday(s.day) == w]

    reference_sessions = [s for s in others if monday(s.day) == reference_week]
    keep = len(reference_sessions) - 1
    had_quality = any(s.kind in QUALITY for s in reference_sessions)
    first = min((s.day for s in planned), default=race_day)
    for w in taper:
        if w < monday(first):
            continue  # a week already run, before the Plan
        sessions = week_of(w)
        if len(sessions) < keep:
            out.append(
                Violation(
                    Guard.TAPER,
                    f"Semaine du {w:%d/%m} : {len(sessions)} séances, garde au moins "
                    f"{keep} séances pendant l'affûtage.",
                    w,
                )
            )
        if had_quality and w != monday(race_day):
            if not any(s.kind in QUALITY for s in sessions):
                out.append(
                    Violation(
                        Guard.TAPER,
                        f"Semaine du {w:%d/%m} : garde une séance de qualité "
                        "pendant l'affûtage.",
                        w,
                    )
                )
    return out
