"""Story 4.1: attach_runs with the fakes, from received runs to réalisée (AD-22)."""

from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest
from support.fakes import ATHLETE
from unit.test_plans import PROFILE, World

from running.application.attachment import attach_runs
from running.application.ports.facts import BestEffort, ReceivedRun
from running.application.runner_profile import validate_profile
from running.application.trial_reset import TrialResetRefused, reset_trial_state
from running.domain.attachment import AttachmentStatus
from running.domain.pace_threshold import ThresholdStatus
from running.domain.plan import WorkoutStatus


def active_world():
    world = World()
    plan = world.accept(world.proposed())
    with world.store.transaction() as tx:
        workouts = tx.workouts(plan.id)
    return world, workouts[0]


def received(rid: str, at: datetime, metres: int) -> ReceivedRun:
    return ReceivedRun(rid, at, metres, metres // 3)


def attach(world) -> int:
    return attach_runs(world.store, world.facts, world.clock, ATHLETE)


def test_a_run_of_the_day_makes_the_seance_done() -> None:
    world, w = active_world()
    day = datetime(w.day.year, w.day.month, w.day.day, 18, 0)
    world.facts.received = [received("i10", day, w.distance_m)]

    assert attach(world) == 1
    (a,) = world.m.attachments.values()
    assert (a.workout_id, a.status) == (w.id, AttachmentStatus.CONFIRMED)
    assert world.m.workouts[w.id].status is WorkoutStatus.DONE

    assert attach(world) == 0  # the same sync again: one attachment


def test_runs_before_the_profile_validation_ask_nothing() -> None:
    world, w = active_world()
    validated = world.m.profiles[ATHLETE].validated_at
    before = validated.replace(tzinfo=None) - timedelta(days=2)
    world.facts.received = [received("old", before, 10000)]
    assert attach(world) == 0
    assert world.m.attachments == {}


def test_without_an_active_plan_a_run_is_a_course_libre() -> None:
    world = World()
    world.facts.received = [received("i10", datetime(2026, 12, 29, 7, 0), 8000)]
    assert attach(world) == 1
    (a,) = world.m.attachments.values()
    assert (a.status, a.workout_id) == (AttachmentStatus.UNPLANNED, None)


def test_the_trial_reset_keeps_history_and_costs_and_reestimates() -> None:
    world, w = active_world()
    day = datetime(w.day.year, w.day.month, w.day.day, 18, 0)
    world.facts.received = [received("i10", day, w.distance_m)]
    attach(world)
    calls = list(world.m.llm_calls)
    history = world.m.history.get(ATHLETE)

    world.facts.efforts = [  # enough distances for a new estimate
        BestEffort("i9", date(2026, 12, 7), 3000, 690, "gap"),
        BestEffort("i8", date(2026, 11, 12), 5000, 1200, "gap"),
        BestEffort("i7", date(2026, 10, 8), 10000, 2560, "gap"),
    ]

    reset_trial_state(world.store, world.facts, world.clock, ATHLETE, False)

    assert ATHLETE not in world.m.profiles
    assert world.m.plans == {} and world.m.workouts == {} and world.m.goals == {}
    assert world.m.attachments == {} and world.m.outbox == []
    assert world.m.llm_calls == calls and world.m.history.get(ATHLETE) == history
    (estimate,) = world.m.thresholds[ATHLETE]
    assert estimate.status is ThresholdStatus.ESTIMATED

    # Validated again: only the runs done after it will ask for a Ressenti.
    world.clock.instant += timedelta(days=3)
    validate_profile(world.store, world.clock, ATHLETE, PROFILE, 265)
    assert attach(world) == 0


def test_the_trial_reset_is_refused_while_publication_is_on() -> None:
    world, _ = active_world()
    with pytest.raises(TrialResetRefused):
        reset_trial_state(world.store, world.facts, world.clock, ATHLETE, True)
    assert ATHLETE in world.m.profiles


def test_a_run_received_late_makes_a_missed_seance_done() -> None:
    """Marked missed in the night, its run arrives in the morning (AD-21)."""
    world, w = active_world()
    world.m.workouts[w.id] = replace(w, status=WorkoutStatus.MISSED)
    at = datetime(w.day.year, w.day.month, w.day.day, 18, 0)
    world.facts.received = [received("late", at, w.distance_m)]
    assert attach(world) == 1
    (a,) = world.m.attachments.values()
    assert (a.workout_id, a.status) == (w.id, AttachmentStatus.CONFIRMED)
    assert world.m.workouts[w.id].status is WorkoutStatus.DONE
