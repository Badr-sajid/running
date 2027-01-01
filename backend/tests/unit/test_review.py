"""Story 5.4: the Bilan of a Plan, frozen once, without AI (FR8, AR28)."""

from dataclasses import replace
from datetime import datetime, timedelta

import pytest
from support.fakes import ATHLETE
from unit.test_advance_calendar import at
from unit.test_attach_runs import active_world, attach, received

from running.application.advance_calendar import advance_calendar
from running.application.plans import cancel_workout, stop_plan
from running.application.ports.facts import BestEffort, LoadDay, RunSummary
from running.application.review import ReviewError, latest_review_plan, plan_review
from running.domain.attachment import AttachmentStatus
from running.domain.feeling import Feeling, GivenFeeling
from running.domain.session import SessionType


def plan_of(world):
    ((_, plan),) = world.m.plans.items()
    return plan[1]


def give(world, rid: str, value: Feeling = Feeling.NORMAL) -> None:
    world.m.feelings[(ATHLETE, rid)] = GivenFeeling(rid, value, world.clock.now())


def run_on(world, rid: str, w, metres: int | None = None, hour: int = 18):
    day = w.day
    started = datetime(day.year, day.month, day.day, hour)
    world.facts.received.append(received(rid, started, metres or w.distance_m))
    world.facts.summaries[rid] = RunSummary(
        rid,
        started,
        metres or w.distance_m,
        (metres or w.distance_m) // 3,
        150,
        300,
        "x",
    )


def bilan(world):
    return plan_review(
        world.store, world.facts, world.facts, world.clock, ATHLETE, plan_of(world).id
    )


def ended_world():
    """Two Séances run, one with a free run the same week, then the Plan to its end."""
    world, _ = active_world()
    world.facts.received = []
    ordered = sorted(world.m.workouts.values(), key=lambda w: w.day)
    run_on(world, "r1", ordered[0])
    run_on(world, "r2", ordered[1], metres=ordered[1].distance_m - 500)
    free_day = ordered[0].day + timedelta(days=1)
    world.facts.received.append(
        received("free", datetime(free_day.year, free_day.month, free_day.day, 7), 5000)
    )
    world.facts.summaries["free"] = RunSummary(
        "free",
        datetime(free_day.year, free_day.month, free_day.day, 7),
        5000,
        1700,
        140,
        340,
        "x",
    )
    at(world, ordered[1].day, 20)
    attach(world)
    at(world, ordered[-1].day + timedelta(days=1))
    advance_calendar(world.store, world.clock, ATHLETE)
    return world, ordered


def test_the_bilan_waits_for_every_ressenti() -> None:
    world, _ = ended_world()
    give(world, "r1")
    with pytest.raises(ReviewError) as refused:
        bilan(world)
    assert refused.value.code == "FEELING_REQUIRED"
    assert sorted(refused.value.pending) == ["free", "r2"]


def test_the_bilan_counts_volume_seances_feelings_and_free_runs() -> None:
    world, ordered = ended_world()
    for rid, value in (
        ("r1", Feeling.EASY),
        ("r2", Feeling.HARD),
        ("free", Feeling.NORMAL),
    ):
        give(world, rid, value)
    world.facts.load = [
        LoadDay(ordered[0].day, 40, 31.5, 0.0),
        LoadDay(ordered[-1].day, 45, 34.0, 0.0),
    ]
    r = bilan(world)
    assert r.ended == "finished"
    assert r.sessions_done == 2 and r.sessions_planned == len(ordered)
    assert r.sessions_missed == len(ordered) - 2
    assert r.planned_m == sum(w.distance_m for w in ordered)
    assert r.done_m == ordered[0].distance_m + ordered[1].distance_m - 500 + 5000
    assert r.feelings == {"easy": 1, "normal": 1, "hard": 1}
    assert [f.icu_activity_id for f in r.free_runs] == ["free"]
    assert (r.ctl_start, r.ctl_end) == (31.5, 34.0)
    assert r.chrono_s is None  # a target date without effort on the distance
    assert r.respected == 0  # no Conformité computed in this world


def test_a_bilan_frozen_before_the_respected_count_still_reads() -> None:
    from running.domain.review import Review

    world, _ = ended_world()
    for rid in ("r1", "r2", "free"):
        give(world, rid)
    raw = bilan(world).to_json()
    del raw["respected"]
    for e in raw["records"]:
        e.pop("previous_s", None)
    assert Review.from_json(raw).respected is None


def test_the_bilan_is_frozen_once() -> None:
    world, _ = ended_world()
    for rid in ("r1", "r2", "free"):
        give(world, rid)
    first = bilan(world)
    world.facts.load = [LoadDay(first.first_day, 1, 99.0, 0.0)]
    assert bilan(world) == first
    assert latest_review_plan(world.store, ATHLETE) == plan_of(world).id


def test_a_stopped_plan_counts_until_its_stop_and_cancelled_apart() -> None:
    world, _ = active_world()
    world.facts.received = []
    ordered = sorted(world.m.workouts.values(), key=lambda w: w.day)
    cancel_workout(world.store, world.jobs, world.clock, ATHLETE, ordered[0].id)
    at(world, ordered[2].day, 9)
    stop_plan(world.store, world.jobs, world.clock, ATHLETE, plan_of(world).id)
    r = bilan(world)
    assert r.ended == "cancelled" and r.last_day == ordered[2].day
    assert [c.reason for c in r.cancelled][:1] == ["Annulée par toi."]
    assert all(c.reason == "Plan arrêté." for c in r.cancelled[1:])
    kept = [w for w in ordered[1:] if w.day < ordered[2].day]  # today goes too
    assert r.planned_m == sum(w.distance_m for w in kept)


def test_a_race_shows_its_chrono_and_records_are_kept() -> None:
    world, _ = active_world()
    world.facts.received = []
    ordered = sorted(world.m.workouts.values(), key=lambda w: w.day)
    race = replace(ordered[-1], kind=SessionType.RACE)
    world.m.workouts[race.id] = race
    run_on(world, "race", race, hour=9)
    world.facts.summaries["race"] = replace(
        world.facts.summaries["race"], moving_time_s=2650
    )
    world.facts.efforts = [
        BestEffort("old", ordered[0].day - timedelta(days=60), 5000, 1300, "real"),
        BestEffort("race", race.day, 5000, 1250, "real"),
        BestEffort("race", race.day, 5000, 1100, "gap"),  # never a real time
    ]
    at(world, race.day + timedelta(days=1))
    attach(world)
    advance_calendar(world.store, world.clock, ATHLETE)
    give(world, "race")
    r = bilan(world)
    assert r.chrono_s == 2650
    assert [(e.distance_m, e.time_s) for e in r.records] == [(5000, 1250)]
    assert r.records[0].previous_s == 1300  # the record it beat, for « contre »


def test_the_history_lists_closed_plans_newest_first() -> None:
    from running.application.review import history

    world, ordered = ended_world()
    (past,) = history(world.store, world.clock, ATHLETE)
    assert (past.plan_id, past.ended) == (plan_of(world).id, "finished")
    assert (past.first_day, past.last_day) == (ordered[0].day, ordered[-1].day)
    empty, _ = active_world()
    assert history(empty.store, empty.clock, ATHLETE) == []


def test_a_run_answered_no_course_libre_counts_in_the_bilan() -> None:
    world, _ = ended_world()
    key = (ATHLETE, "free")
    world.m.attachments[key] = replace(
        world.m.attachments[key], status=AttachmentStatus.REJECTED
    )
    for rid in ("r1", "r2", "free"):
        give(world, rid)
    r = bilan(world)
    assert [f.icu_activity_id for f in r.free_runs] == ["free"]
    assert r.feelings["normal"] == 3
