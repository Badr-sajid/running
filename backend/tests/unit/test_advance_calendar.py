"""Story 4.9: the Plan follows the calendar, without reproach (FR7, FR18, AR25)."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from support.fakes import ATHLETE
from unit.test_attach_runs import active_world, attach, received

from running.application.advance_calendar import advance_calendar
from running.application.feelings import answer_attachment
from running.domain.plan import PlanStatus, WorkoutStatus


def at(world, day, hour: int = 12) -> None:
    """An instant in the athlete's time zone, whatever the machine's (CI is UTC)."""
    with world.store.transaction() as tx:
        zone = ZoneInfo(tx.profile(ATHLETE).timezone)
    world.clock.instant = datetime(day.year, day.month, day.day, hour, 0, tzinfo=zone)


def statuses(world) -> dict:
    return {w.day: w.status for w in world.m.workouts.values()}


def test_yesterdays_seance_without_a_run_becomes_missed_and_nothing_moves() -> None:
    world, w = active_world()
    at(world, w.day + timedelta(days=1))
    before = {x.id: x.day for x in world.m.workouts.values()}

    assert advance_calendar(world.store, world.clock, ATHLETE) >= 1
    assert world.m.workouts[w.id].status is WorkoutStatus.MISSED
    assert {x.id: x.day for x in world.m.workouts.values()} == before
    assert advance_calendar(world.store, world.clock, ATHLETE) == 0  # idempotent


def test_todays_seance_is_never_missed_before_its_day_ends() -> None:
    world, w = active_world()
    at(world, w.day, 23)
    advance_calendar(world.store, world.clock, ATHLETE)
    assert world.m.workouts[w.id].status is WorkoutStatus.PLANNED


def test_a_missed_seance_confirmed_later_becomes_done() -> None:
    world, w = active_world()
    at(world, w.day + timedelta(days=1), 20)
    advance_calendar(world.store, world.clock, ATHLETE)
    late = datetime(w.day.year, w.day.month, w.day.day, 7, 0) + timedelta(days=1)
    world.facts.received = [received("i11", late, w.distance_m)]
    attach(world)
    (a,) = world.m.attachments.values()
    answer_attachment(world.store, world.jobs, world.clock, ATHLETE, "i11", True)
    assert world.m.workouts[w.id].status is WorkoutStatus.DONE
    assert a.workout_id == w.id


def test_the_day_after_the_last_seance_the_plan_is_finished() -> None:
    world, _ = active_world()
    last = max(x.day for x in world.m.workouts.values())
    at(world, last, 20)
    advance_calendar(world.store, world.clock, ATHLETE)
    (plan,) = [p for _, p in world.m.plans.values()]
    assert plan.status is PlanStatus.ACTIVE

    at(world, last + timedelta(days=1))
    advance_calendar(world.store, world.clock, ATHLETE)
    (plan,) = [p for _, p in world.m.plans.values()]
    assert plan.status is PlanStatus.FINISHED
    assert set(statuses(world).values()) <= {WorkoutStatus.MISSED}
    assert advance_calendar(world.store, world.clock, ATHLETE) == 0
