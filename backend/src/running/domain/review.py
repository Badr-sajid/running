"""The Bilan of a Plan (story 5.4, FR8, AR28, UX-DR28): computed once, without AI.

Everything is counted from what the app holds: the Séances, the runs attached, their
Ressentis and Conformités. CTL is shown as indicative only (AD-26).
"""

from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from typing import Any

from running.domain.feeling import Feeling
from running.domain.plan import StoredWorkout, WorkoutStatus
from running.domain.session import SessionType


@dataclass(frozen=True)
class RunLine:
    """A run of the Plan's period, attached to a Séance or free."""

    icu_activity_id: str
    day: date
    distance_m: int
    moving_time_s: int
    feeling: Feeling
    workout_id: str | None  # None: a Course libre
    score_pct: int | None = None  # its Conformité, when evaluated
    evaluable: bool = True
    respected: bool | None = None  # its verdict, when evaluated


@dataclass(frozen=True)
class Effort:
    distance_m: int
    time_s: int
    day: date
    previous_s: int | None = None  # the record it beat, on a record of the Plan


@dataclass(frozen=True)
class Cancelled:
    name: str
    day: date
    reason: str


@dataclass(frozen=True)
class Review:
    plan_id: str
    ended: str  # finished or cancelled
    first_day: date
    last_day: date  # the stop day of a stopped Plan
    goal_distance_m: int
    goal_time_s: int
    race: bool
    chrono_s: int | None  # None: « pas de chrono »
    planned_m: int
    done_m: int
    sessions_planned: int
    sessions_done: int
    sessions_missed: int
    cancelled: list[Cancelled]
    compliance_pct: int | None  # average of the evaluated ones
    evaluated: int
    not_evaluable: int  # counted out of the average
    ctl_start: float | None
    ctl_end: float | None
    records: list[Effort]
    feelings: dict[str, int]
    free_runs: list[RunLine] = field(default_factory=list)
    partial: bool = False  # intervals.icu did not answer: the runs received only
    respected: int | None = None  # Séances respectées; None on a Bilan frozen before

    def to_json(self) -> dict[str, Any]:
        out = asdict(self)

        def dates(value: Any) -> Any:
            if isinstance(value, date):
                return value.isoformat()
            if isinstance(value, dict):
                return {k: dates(v) for k, v in value.items()}
            if isinstance(value, list):
                return [dates(v) for v in value]
            return value

        return dates(out)

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> "Review":
        d = date.fromisoformat
        return cls(
            **{
                **raw,
                "first_day": d(raw["first_day"]),
                "last_day": d(raw["last_day"]),
                "cancelled": [
                    Cancelled(c["name"], d(c["day"]), c["reason"])
                    for c in raw["cancelled"]
                ],
                "records": [
                    Effort(
                        e["distance_m"], e["time_s"], d(e["day"]), e.get("previous_s")
                    )
                    for e in raw["records"]
                ],
                "free_runs": [
                    RunLine(
                        **{**r, "day": d(r["day"]), "feeling": Feeling(r["feeling"])}
                    )
                    for r in raw["free_runs"]
                ],
            }
        )


def records(during: Sequence[Effort], before: Sequence[Effort]) -> list[Effort]:
    """The best effort of each distance during the Plan, when it beats all before."""
    best: dict[int, Effort] = {}
    for e in during:
        if e.distance_m not in best or e.time_s < best[e.distance_m].time_s:
            best[e.distance_m] = e
    out = []
    for distance, effort in sorted(best.items()):
        earlier = [b.time_s for b in before if b.distance_m == distance]
        if not earlier or effort.time_s < min(earlier):
            out.append(replace(effort, previous_s=min(earlier) if earlier else None))
    return out


def review(
    *,
    plan_id: str,
    ended: str,
    first_day: date,
    last_day: date,
    goal_distance_m: int,
    goal_time_s: int,
    race: bool,
    workouts: Sequence[StoredWorkout],
    runs: Sequence[RunLine],
    cancel_reasons: dict[str, str],
    efforts_during: Sequence[Effort],
    efforts_before: Sequence[Effort],
    ctl: Sequence[float],
    partial: bool,
) -> Review:
    kept = [
        w
        for w in workouts
        if w.status is not WorkoutStatus.CANCELLED and w.day <= last_day
    ]
    cancelled = [
        Cancelled(
            str(w.snapshot.get("name", "")),
            w.day,
            cancel_reasons.get(str(w.snapshot.get("cancel_reason", "")), "Annulée."),
        )
        for w in workouts
        if w.status is WorkoutStatus.CANCELLED
        and w.snapshot.get("cancel_reason") != "revised"  # replaced, not counted
    ]
    scored = [r.score_pct for r in runs if r.evaluable and r.score_pct is not None]
    races = {str(w.id) for w in workouts if w.kind is SessionType.RACE}
    race_run = next((r for r in runs if r.workout_id in races), None)
    if race_run is not None:
        chrono: int | None = race_run.moving_time_s
    else:
        on_distance = [
            e.time_s for e in efforts_during if e.distance_m == goal_distance_m
        ]
        chrono = min(on_distance) if on_distance and not race else None
    feelings = {f.value: 0 for f in Feeling}
    for r in runs:
        feelings[r.feeling.value] += 1
    return Review(
        plan_id=plan_id,
        ended=ended,
        first_day=first_day,
        last_day=last_day,
        goal_distance_m=goal_distance_m,
        goal_time_s=goal_time_s,
        race=race,
        chrono_s=chrono,
        planned_m=sum(w.distance_m for w in kept),
        done_m=sum(r.distance_m for r in runs),
        sessions_planned=len(kept),
        sessions_done=sum(w.status is WorkoutStatus.DONE for w in kept),
        sessions_missed=sum(w.status is WorkoutStatus.MISSED for w in kept),
        cancelled=cancelled,
        compliance_pct=round(sum(scored) / len(scored)) if scored else None,
        evaluated=len(scored),
        not_evaluable=sum(1 for r in runs if r.workout_id and not r.evaluable),
        ctl_start=ctl[0] if ctl else None,
        ctl_end=ctl[-1] if ctl else None,
        records=records(efforts_during, efforts_before),
        feelings=feelings,
        free_runs=[r for r in runs if r.workout_id is None],
        partial=partial,
        respected=sum(
            1 for r in runs if r.evaluable and r.score_pct is not None and r.respected
        ),
    )
