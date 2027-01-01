"""Attaching a run to the planned Séance (FR11, AD-22): one decision per run."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import StrEnum
from uuid import UUID

from running.domain.parameters import Parameters
from running.domain.plan import WorkoutStatus


class AttachmentStatus(StrEnum):
    PROPOSED = "proposed"  # a question before the Ressenti (story 4.3)
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    UNPLANNED = "unplanned"  # a Course libre


class Reason(StrEnum):
    SAME_DAY = "same_day"
    SHORT = "short"  # same day, under attach_short_pct of the planned distance
    DAY_BEFORE = "day_before"
    DAY_AFTER = "day_after"


# Who holds a Séance: until the Ressenti, a longer run of the same day takes it back.
HOLDING = (AttachmentStatus.PROPOSED, AttachmentStatus.CONFIRMED)


@dataclass(frozen=True)
class Run:
    icu_activity_id: str
    started_at: datetime  # local wall time (AR18): its date is the local day
    day: date
    distance_m: int


@dataclass(frozen=True)
class Candidate:
    """A Séance of the active Plan."""

    workout_id: UUID
    day: date
    kind: str
    distance_m: int
    status: WorkoutStatus


@dataclass(frozen=True)
class Attachment:
    icu_activity_id: str
    started_at: datetime
    day: date
    distance_m: int
    workout_id: UUID | None
    status: AttachmentStatus
    reason: Reason | None
    # Set once the Ressenti is given (story 4.2): the attachment no longer moves.
    locked: bool = False


@dataclass(frozen=True)
class Decisions:
    attachments: list[Attachment]  # new or changed rows
    done: list[UUID]  # Séances that become réalisées


def attach(
    runs: Sequence[Run],
    workouts: Sequence[Candidate],
    existing: Sequence[Attachment],
    p: Parameters,
) -> Decisions:
    """Decide for every run not attached yet, oldest first (AD-15).

    Same day first, then the day before if not done, then the day after; a race
    only on its day. Two runs on one day: the longest holds the Séance, and may
    still take it from a shorter one until that one has its Ressenti."""
    rows = {a.icu_activity_id: a for a in existing}
    changed: dict[str, Attachment] = {}
    done: list[UUID] = []
    for run in sorted(runs, key=lambda r: r.started_at):
        if run.icu_activity_id in rows:
            continue  # decided once (idempotent)
        holders = {
            a.workout_id: a
            for a in rows.values()
            if a.workout_id is not None and a.status in HOLDING
        }
        decision = _decide(run, workouts, holders, p)
        held = holders.get(decision.workout_id) if decision.workout_id else None
        if held is not None:
            # Only reached for a same-day run longer than an unlocked holder.
            freed = replace(
                held, workout_id=None, status=AttachmentStatus.UNPLANNED, reason=None
            )
            rows[held.icu_activity_id] = changed[held.icu_activity_id] = freed
        rows[run.icu_activity_id] = changed[run.icu_activity_id] = decision
        if decision.status is AttachmentStatus.CONFIRMED and decision.workout_id:
            done.append(decision.workout_id)
    return Decisions(list(changed.values()), done)


def _decide(
    run: Run,
    workouts: Sequence[Candidate],
    holders: dict[UUID | None, Attachment],
    p: Parameters,
) -> Attachment:
    free = Attachment(
        run.icu_activity_id,
        run.started_at,
        run.day,
        run.distance_m,
        None,
        AttachmentStatus.UNPLANNED,
        None,
    )
    # A missed Séance too: its run may arrive after the night's sync (AD-21).
    same_day = _on(
        workouts,
        run.day,
        (WorkoutStatus.PLANNED, WorkoutStatus.MISSED, WorkoutStatus.DONE),
    )
    for w in same_day:
        held = holders.get(w.workout_id)
        if w.status is WorkoutStatus.DONE and held is None:
            continue  # done by an attachment of an earlier Plan state
        if held is not None and (held.locked or held.distance_m >= run.distance_m):
            continue
        short = (
            w.kind != "race"
            and run.distance_m * 100 < w.distance_m * p.attach_short_pct
        )
        if short:
            return replace(
                free,
                workout_id=w.workout_id,
                status=AttachmentStatus.PROPOSED,
                reason=Reason.SHORT,
            )
        return replace(
            free,
            workout_id=w.workout_id,
            status=AttachmentStatus.CONFIRMED,
            reason=Reason.SAME_DAY,
        )
    if same_day:
        return free  # the Séance of the day went to a longer run: a Course libre
    open_ = (WorkoutStatus.PLANNED, WorkoutStatus.MISSED)
    for day, reason in (
        (run.day - timedelta(days=1), Reason.DAY_BEFORE),
        (run.day + timedelta(days=1), Reason.DAY_AFTER),
    ):
        for w in _on(workouts, day, open_):
            if w.kind == "race" or w.workout_id in holders:
                continue
            return replace(
                free,
                workout_id=w.workout_id,
                status=AttachmentStatus.PROPOSED,
                reason=reason,
            )
    return free


def _on(
    workouts: Sequence[Candidate], day: date, statuses: tuple[WorkoutStatus, ...]
) -> list[Candidate]:
    return [w for w in workouts if w.day == day and w.status in statuses]
