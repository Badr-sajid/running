"""The changes an Ajustement writes (epic 6): cancel, move, turn into a footing,
shorten to a cap. One function builds the Séance after the change, for the display
as for the confirmation, so both agree (AD-4). Never a regeneration."""

from dataclasses import replace
from uuid import UUID

from running.application.plans import _settings
from running.application.ports.clock import Clock
from running.application.ports.store import Tx
from running.domain.intensity import IntensityRef
from running.domain.plan import StoredWorkout, WorkoutStatus
from running.domain.proposal import Change
from running.domain.session import (
    PURPOSES,
    SessionType,
    Volume,
    VolumeUnit,
    build,
    main_volume,
    planned_distance_m,
    planned_duration_s,
    rescale,
    title,
)


def name(w: StoredWorkout) -> str:
    return str(w.snapshot.get("name", ""))


def footing(
    tx: Tx, athlete_id: UUID, w: StoredWorkout, metres: int, why: str
) -> StoredWorkout:
    """The same day as an endurance footing of `metres`, built by the builder."""
    plan = tx.plan(w.plan_id)
    assert plan is not None
    settings = _settings(tx, athlete_id, plan)
    volume = Volume(max(1000, round(metres / 100) * 100), VolumeUnit.METRES)
    blocks = build(SessionType.EASY, volume, IntensityRef.Z2, settings)
    return replace(
        w,
        kind=SessionType.EASY,
        ref=IntensityRef.Z2,
        volume=volume,
        blocks=blocks,
        distance_m=planned_distance_m(blocks, settings),
        duration_s=planned_duration_s(blocks, settings),
        purpose=PURPOSES[SessionType.EASY],
        justification=None,
        snapshot={
            **w.snapshot,
            "name": title(SessionType.EASY, volume, blocks),
            "format": "classic",
            "adjusted": why,
        },
    )


def shrunk(tx: Tx, athlete_id: UUID, w: StoredWorkout, cap_m: int) -> StoredWorkout:
    """Same type and structure, its work lowered until the whole run fits the cap:
    fewer repetitions or a shorter work Bloc, warm-up and cool-down kept."""
    plan = tx.plan(w.plan_id)
    assert plan is not None
    settings = _settings(tx, athlete_id, plan)
    step = 100 if w.volume.unit is VolumeUnit.METRES else 30
    # The ratio once, then step by step: never shorter than the cap asks for.
    amount = max(step, w.volume.amount * cap_m // max(w.distance_m, 1) // step * step)
    while True:
        blocks = rescale(w.kind, w.blocks, Volume(amount, w.volume.unit), settings)
        distance = planned_distance_m(blocks, settings)
        if distance <= cap_m or amount <= step:
            break
        amount -= step
    volume = main_volume(w.kind, blocks, settings)
    return replace(
        w,
        volume=volume,
        blocks=blocks,
        distance_m=distance,
        duration_s=planned_duration_s(blocks, settings),
        snapshot={
            **w.snapshot,
            "name": title(w.kind, volume, blocks, w.format),
            "adjusted": "cap_breach",
        },
    )


def cancel_change(w: StoredWorkout, reason: str) -> Change:
    return Change(w.id, name(w), w.day, w.distance_m, cancel_reason=reason)


def footing_change(
    tx: Tx, athlete_id: UUID, w: StoredWorkout, metres: int, why: str
) -> Change:
    easy = footing(tx, athlete_id, w, metres, why)
    return Change(
        w.id,
        name(w),
        w.day,
        w.distance_m,
        after_name=name(easy),
        after_day=w.day,
        after_distance_m=easy.volume.amount,
        after_kind=SessionType.EASY.value,
        cancel_reason=why,
    )


def shrink_change(tx: Tx, athlete_id: UUID, w: StoredWorkout, cap_m: int) -> Change:
    smaller = shrunk(tx, athlete_id, w, cap_m)
    return Change(
        w.id,
        name(w),
        w.day,
        w.distance_m,
        after_name=name(smaller),
        after_day=w.day,
        after_distance_m=smaller.distance_m,
        shrink_to_m=cap_m,
    )


def apply_changes(
    tx: Tx, clock: Clock, athlete_id: UUID, changes: tuple[Change, ...]
) -> None:
    """Writes each change with its outbox row (AD-5)."""
    now = clock.now()
    for change in changes:
        w = tx.workout(change.workout_id)
        assert w is not None
        if change.cancelled:
            after = replace(
                w,
                status=WorkoutStatus.CANCELLED,
                snapshot={**w.snapshot, "cancel_reason": change.cancel_reason or ""},
            )
            tx.save_workouts(w.plan_id, [after])
            tx.enqueue_publication(athlete_id, w.id, "delete", now)
            continue
        if change.after_kind is not None:
            assert change.after_distance_m is not None
            after = footing(
                tx, athlete_id, w, change.after_distance_m, change.cancel_reason or ""
            )
        elif change.shrink_to_m is not None:
            after = shrunk(tx, athlete_id, w, change.shrink_to_m)
        else:
            assert change.after_day is not None
            after = replace(w, day=change.after_day)
        tx.save_workouts(w.plan_id, [after])
        tx.enqueue_publication(athlete_id, w.id, "upsert", now)
