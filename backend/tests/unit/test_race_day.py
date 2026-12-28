"""Story 5.3: run my Épreuve, its chrono, and the end of the Plan (FR7, FR11, FR13)."""

from dataclasses import replace
from datetime import datetime, timedelta

from support.fake_athletes import ATHLETE_ID, FixedClock
from support.fakes import ATHLETE
from unit.test_advance_calendar import at
from unit.test_api_attachment_answer import active, first_workout
from unit.test_attach_runs import active_world, attach, received

from running.application.advance_calendar import advance_calendar
from running.application.attachment import attach_runs
from running.application.compliance import evaluate_compliances
from running.application.plans import overview
from running.application.ports.facts import ReceivedRun, RunSummary
from running.domain.attachment import AttachmentStatus
from running.domain.plan import PlanStatus, WorkoutStatus
from running.domain.session import SessionType


def race_world():
    """The active Plan's last Séance turned into its Épreuve."""
    world, _ = active_world()
    last = max(world.m.workouts.values(), key=lambda w: w.day)
    race = replace(last, kind=SessionType.RACE)
    world.m.workouts[race.id] = race
    return world, race


def plan_status(world) -> PlanStatus:
    (plan,) = [p for _, p in world.m.plans.values()]
    return plan.status


def test_only_a_run_on_its_day_is_attached_to_the_race() -> None:
    world, race = race_world()
    day = race.day
    before = datetime(day.year, day.month, day.day, 9) - timedelta(days=1)
    world.facts.received = [received("eve", before, race.distance_m)]
    at(world, day, 8)
    attach(world)
    assert world.m.attachments[(ATHLETE, "eve")].workout_id != race.id

    world.facts.received.append(
        received("race", datetime(day.year, day.month, day.day, 9), race.distance_m)
    )
    attach(world)
    a = world.m.attachments[(ATHLETE, "race")]
    assert (a.workout_id, a.status) == (race.id, AttachmentStatus.CONFIRMED)


def test_the_plan_waits_3_days_then_ends_and_the_race_is_missed() -> None:
    world, race = race_world()
    for extra in (1, 2, 3):
        at(world, race.day + timedelta(days=extra))
        advance_calendar(world.store, world.clock, ATHLETE)
        assert plan_status(world) is PlanStatus.ACTIVE
        assert overview(world.store, world.clock, ATHLETE).awaiting_race
    at(world, race.day + timedelta(days=4))
    advance_calendar(world.store, world.clock, ATHLETE)
    assert plan_status(world) is PlanStatus.FINISHED
    assert world.m.workouts[race.id].status is WorkoutStatus.MISSED


def test_a_late_race_run_ends_the_plan_at_once() -> None:
    world, race = race_world()
    at(world, race.day + timedelta(days=2))
    advance_calendar(world.store, world.clock, ATHLETE)
    day = race.day
    world.facts.received = [
        received("race", datetime(day.year, day.month, day.day, 9), race.distance_m)
    ]
    attach(world)
    advance_calendar(world.store, world.clock, ATHLETE)
    assert plan_status(world) is PlanStatus.FINISHED
    assert world.m.workouts[race.id].status is WorkoutStatus.DONE


def test_the_race_shows_its_chrono_against_the_one_aimed() -> None:
    api = active()
    w = first_workout(api)
    memory = api.store.memory
    memory.workouts[w.id] = replace(memory.workouts[w.id], kind=SessionType.RACE)
    run_at = datetime(w.day.year, w.day.month, w.day.day, 9, 0)
    api.facts.received = [ReceivedRun("r1", run_at, 10000, 2650)]
    api.facts.summaries["r1"] = RunSummary(
        "r1", run_at, 10000, 2650, 172, 265, "strava"
    )
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)
    evaluate_compliances(api.store, api.facts, FixedClock(), ATHLETE_ID)
    assert memory.compliances == {}  # no Conformité for an Épreuve
    api.http.post("/feelings", json={"icu_activity_id": "r1", "value": "hard"})

    run = api.http.get("/runs/r1").json()
    assert run["race"] is True and run["compliance_status"] is None
    chrono = run["figures"][0]
    assert (chrono["kind"], chrono["value"], chrono["low"]) == ("chrono", 2650, 2700)


def test_a_plan_validated_while_waiting_finishes_the_old_one() -> None:
    from running.application.ports.facts import RunDay

    world, race = race_world()
    old = {w.id for w in world.m.workouts.values()}
    world.facts.run_days = list(world.facts.run_days) + [
        RunDay(w.day, w.distance_m) for w in world.m.workouts.values()
    ]
    new = world.proposed()
    for w in list(world.m.workouts.values()):
        if w.id not in old:  # the new Plan, five weeks later
            world.m.workouts[w.id] = replace(w, day=w.day + timedelta(weeks=5))
    at(world, race.day + timedelta(days=1))

    world.accept(new, replace_active=True)

    statuses = {p.id: p.status for _, p in world.m.plans.values()}
    assert sorted(statuses.values()) == [PlanStatus.ACTIVE, PlanStatus.FINISHED]
    assert world.m.workouts[race.id].status is WorkoutStatus.MISSED
