"""Story 7.6: Mode Reprise, after 14 days or more without a run (AD-28, FR24)."""

import json
from dataclasses import replace
from datetime import date, timedelta
from types import SimpleNamespace
from uuid import UUID

import pytest
from support.fake_athletes import ATHLETE_ID, FixedClock
from support.llm import blocks
from unit.test_api_epic3 import GOAL, MONDAY, TARGET, TODAY, Api
from unit.test_plan_generation import INPUT

from running.application.edit_workout import race_pace_too_early
from running.application.plan_generation import facts_text
from running.application.ports.facts import RunDay
from running.application.threshold import correct_threshold
from running.domain.guards import DoneRun, Guard, PlannedSession, Violation
from running.domain.intensity import IntensityRef
from running.domain.pace_threshold import Origin, ThresholdStatus
from running.domain.parameters import Parameters
from running.domain.plan import PlanStatus
from running.domain.recovery import (
    Break,
    Marks,
    check,
    comeback_of,
    factor_pct,
    marks_for,
    recent_break,
    recovery_end_on,
    slowed,
    unreferenced,
)
from running.domain.session import SessionType

P = Parameters()
D = date(2027, 3, 1)  # a Monday


def test_the_break_is_seen_in_progress_or_just_ended() -> None:
    assert recent_break([D - timedelta(20)], D, P) == Break(D - timedelta(20), None)
    ended = [D - timedelta(30), D - timedelta(3)]
    assert recent_break(ended, D, P) == Break(D - timedelta(30), D - timedelta(3))
    old = [D - timedelta(50), D - timedelta(30), D - timedelta(20), D - timedelta(10)]
    assert recent_break(old, D, P) is None  # its comeback is 30 days old
    assert recent_break([D - timedelta(13)], D, P) is None
    assert recent_break([], D, P) is None  # nothing to come back from


def test_the_factor_follows_the_length_of_the_break_and_slows_the_pace() -> None:
    assert (factor_pct(13, P), factor_pct(14, P), factor_pct(28, P)) == (100, 95, 90)
    assert slowed(300, 90) == 333  # the speed × 0.9: a slower pace


def test_the_mode_ends_31_days_after_the_last_run_and_14_after_the_comeback() -> None:
    m = Marks(D - timedelta(10), D - timedelta(20), D - timedelta(28), 40000, 14000)
    assert recovery_end_on(m, P) == D - timedelta(20) + timedelta(31)
    late = replace(m, last_run_before=D - timedelta(60))
    assert recovery_end_on(late, P) == D - timedelta(10) + timedelta(14)


def week(monday: date, *km: int) -> list[DoneRun]:
    return [DoneRun(monday + timedelta(i), k * 1000) for i, k in enumerate(km)]


def test_the_last_normal_week_skips_a_light_one() -> None:
    done = week(D - timedelta(42), 10, 10, 14, 6) + week(D - timedelta(35), 8, 8, 8)
    marks = marks_for(Break(D - timedelta(33), None), done, D, P)
    assert marks.last_normal_week_start == D - timedelta(42)  # 24 km < 75 % of 40
    assert (marks.last_normal_week_volume_m, marks.last_normal_week_longest_m) == (
        40000,
        14000,
    )
    assert marks.started_on == D  # no run since: the first Séance


def planned(day: date, metres: int, goal: bool = False) -> PlannedSession:
    return PlannedSession(
        day, SessionType.EASY, metres, metres // 3, {"GOAL": 600} if goal else None
    )


def test_40_km_and_14_km_bound_the_first_week_to_20_km_and_14_km() -> None:
    m = Marks(D, D - timedelta(20), D - timedelta(28), 40000, 14000)
    ok = [planned(D + timedelta(1), 6000), planned(D + timedelta(6), 14000)]
    assert check(m, ok, P) == []
    long_first = [planned(D + timedelta(1), 15000)]
    assert [v.guard for v in check(m, long_first, P)] == [Guard.RUN_CAP]
    too_much = ok + [planned(D + timedelta(3), 1000)]
    assert [v.guard for v in check(m, too_much, P)] == [Guard.WEEKLY_VOLUME]


def test_no_race_pace_before_the_end_of_the_mode() -> None:
    m = Marks(D, D - timedelta(20), D - timedelta(28), 40000, 14000)
    end = recovery_end_on(m, P)
    early = [planned(D + timedelta(1), 5000), planned(end - timedelta(1), 5000, True)]
    (violation,) = check(m, early, P)
    assert violation.guard is Guard.INTENSITY_BAND and "allure de course" in (
        violation.message
    )
    assert (
        check(m, [planned(D + timedelta(1), 5000), planned(end, 5000, True)], P) == []
    )


def test_the_runs_before_the_break_never_open_the_run_cap() -> None:
    v = Violation(Guard.RUN_CAP, "Aucune course dans les 30 jours avant le 02/03.")
    assert unreferenced(v)
    assert not unreferenced(Violation(Guard.RUN_CAP, "Footing à 15 km : +40 %."))


def test_moving_a_race_pace_seance_before_the_end_is_refused() -> None:
    end = D + timedelta(20)
    c = SimpleNamespace(recovery_end=end)
    goal_step = SimpleNamespace(ref=IntensityRef.GOAL)
    w = SimpleNamespace(
        kind=SessionType.TEMPO, day=end - timedelta(1), blocks=(goal_step,)
    )
    (reason,) = race_pace_too_early(c, w)
    assert "pas d'allure de course avant le" in reason
    assert race_pace_too_early(c, replace_ns(w, day=end)) == ()
    assert race_pace_too_early(c, replace_ns(w, kind=SessionType.RACE)) == ()


def replace_ns(ns: SimpleNamespace, **changes) -> SimpleNamespace:
    return SimpleNamespace(**(vars(ns) | changes))


# --- the whole way: a Plan generated after a break ---


def after_a_break(api: Api) -> None:
    """The fixture's runs end at 16 days or more before today: a break."""
    api.facts.run_days = [
        r for r in api.facts.run_days if r.day < TODAY - timedelta(15)
    ]


def generated(api: Api) -> str:
    goal = api.http.post("/goals", json=GOAL).json()["goal"]["id"]
    started = api.http.post(f"/goals/{goal}/plans")
    assert started.status_code == 202, started.json()
    return started.json()["plan_id"]


def record(api: Api, plan_id: str):
    return api.store.memory.plans[UUID(plan_id)][1]


def proposed(api: Api, plan_id: str) -> None:
    """As if the generation had passed: the guards are tested above."""
    plan = record(api, plan_id)
    with api.store.transaction() as tx:
        tx.save_plan(replace(plan, status=PlanStatus.PROPOSED))


def threshold(api: Api, threshold_id):
    with api.store.transaction() as tx:
        return next(v for v in tx.thresholds(ATHLETE_ID) if v.id == threshold_id)


def test_a_generation_after_a_break_starts_in_mode_reprise_with_slower_paces() -> None:
    api = Api()
    after_a_break(api)
    plan = record(api, generated(api))
    assert plan.recovery is not None
    pinned = threshold(api, plan.pace_threshold_id)
    assert (pinned.origin, pinned.status) == (
        Origin.RECOVERY,
        ThresholdStatus.ESTIMATED,
    )
    assert pinned.s_per_km == slowed(265, 95)  # 14 to 27 days: 95 %
    assert "jours sans courir" in pinned.reason


def test_refused_the_reduced_threshold_is_rejected_accepted_it_is_in_force() -> None:
    api = Api()
    after_a_break(api)
    first = generated(api)
    proposed(api, first)
    assert api.http.post(f"/plans/{first}/abandon").status_code in (200, 204)
    pinned = record(api, first).pace_threshold_id
    assert threshold(api, pinned).status is ThresholdStatus.REJECTED

    goal = api.http.post("/goals", json=GOAL).json()["goal"]["id"]
    second = api.http.post(f"/goals/{goal}/plans").json()["plan_id"]
    proposed(api, second)
    accepted = api.http.post(f"/plans/{second}/acceptance", json={})
    assert accepted.status_code == 200, accepted.json()
    pinned = threshold(api, record(api, second).pace_threshold_id)
    assert pinned.origin is Origin.RECOVERY
    assert pinned.status is ThresholdStatus.CONFIRMED
    assert pinned.effective_from == TODAY  # in force from today


def test_a_threshold_corrected_while_the_reprise_waits_takes_the_factor() -> None:
    api = Api()
    after_a_break(api)
    plan_id = generated(api)
    proposed(api, plan_id)
    old = record(api, plan_id).pace_threshold_id
    correct_threshold(api.store, FixedClock(), ATHLETE_ID, 280)
    new = record(api, plan_id).pace_threshold_id
    assert new != old
    assert threshold(api, old).status is ThresholdStatus.REJECTED
    pinned = threshold(api, new)
    assert (pinned.origin, pinned.s_per_km) == (Origin.RECOVERY, slowed(280, 95))


def test_the_prompt_says_the_mode_and_its_bounds() -> None:
    m = Marks(D, D - timedelta(20), D - timedelta(28), 40000, 14000)
    text = facts_text(replace(INPUT, recovery=m))
    assert "Mode Reprise" in text and "au plus 20000 m" in text
    assert "Mode Reprise" not in facts_text(INPUT)


GENTLE_WEEKS = (  # km on Tuesday, Thursday, Saturday, Sunday
    (3, 3, 3.3, 3.6),
    (3, 3.2, 3.4, 3.9),
    (3.2, 3.4, 3.5, 4.2),
    (2, 2, 2, 2.3),
    (3, 3.2, 3.4, 3.9),
)


def gentle_plan() -> str:
    """A reprise under half the last normal week, then a slow rise."""
    sessions = [
        {
            "date": (MONDAY + timedelta(weeks=w, days=d)).isoformat(),
            "type": "long" if d == 6 else "easy",
            "format": "classic",
            "blocks": blocks(
                "long" if d == 6 else "easy",
                {"amount": round(km * 1000), "unit": "m"},
                "E" if d == 6 else "Z2",
            ),
            "justification": "Reprise.",
        }
        for w, kms in enumerate(GENTLE_WEEKS)
        for d, km in zip((1, 3, 5, 6), kms, strict=True)
    ]
    kept = [s for s in sessions if s["date"] <= TARGET.isoformat()]
    return json.dumps({"plan_rationale": "Reprise douce.", "sessions": kept})


@pytest.mark.parametrize("days_off", [20, 29, 31, 35, 45])
def test_a_plan_of_reprise_can_be_accepted_however_long_the_break(
    days_off: int,
) -> None:
    """Past 30 days, no run is left to refer to: the review follows the same rule as
    the generation."""
    api = Api()
    last = max(r.day for r in api.facts.run_days)
    shift = TODAY - timedelta(days_off) - last
    api.facts.run_days = [
        RunDay(r.day + shift, r.distance_m) for r in api.facts.run_days
    ]
    plan_id = generated(api)
    api.work(plan_id, *[gentle_plan()] * 3)
    plan = record(api, plan_id)
    assert plan.status is PlanStatus.PROPOSED, plan.error_message
    assert api.http.get(f"/plans/{plan_id}").json()["stale"] is None
    accepted = api.http.post(f"/plans/{plan_id}/acceptance", json={})
    assert accepted.status_code == 200, accepted.json()

    # The first Séance also moves by hand: a day without a reference is no refusal.
    first = accepted.json()["weeks"][0]["workouts"][0]["id"]
    wednesday = (MONDAY + timedelta(2)).isoformat()
    moved = api.http.post(f"/workouts/{first}/move", json={"day": wednesday})
    assert moved.status_code == 200, moved.json()


# --- turned off by tools/guards.py for a first Plan (Badr, 2026-12-31) ---


def protections_off(api: Api) -> None:
    from running.application.parameters import set_history_guards

    set_history_guards(api.store, FixedClock(), ATHLETE_ID, on=False)


def test_with_the_protections_off_a_break_is_not_a_reprise() -> None:
    api = Api()
    after_a_break(api)
    protections_off(api)
    plan = record(api, generated(api))
    assert plan.recovery is None
    assert threshold(api, plan.pace_threshold_id).origin is not Origin.RECOVERY


def test_with_the_protections_off_a_long_stop_does_not_refuse_the_plan() -> None:
    api = Api()
    api.facts.run_days = [
        r for r in api.facts.run_days if r.day < TODAY - timedelta(60)
    ]
    protections_off(api)
    assert (
        api.http.post(
            f"/goals/{api.http.post('/goals', json=GOAL).json()['goal']['id']}/plans"
        ).status_code
        == 202
    )


def test_the_week_cut_by_the_break_is_not_the_last_normal_one() -> None:
    full = week(D - timedelta(42), 8, 10, 8, 14)
    full = [replace(r, day=D - timedelta(42 - 2 * i)) for i, r in enumerate(full)]
    cut = week(D - timedelta(35), 12, 12, 9)  # 33 km by Wednesday, then nothing
    marks = marks_for(Break(D - timedelta(33), None), full + cut, D, P)
    assert marks.last_normal_week_start == D - timedelta(42)
    assert marks.last_normal_week_volume_m == 40000
    alone = marks_for(Break(D - timedelta(33), None), cut, D, P)
    assert alone.last_normal_week_start == D - timedelta(35)  # no other week


def test_the_runs_since_the_comeback_count_in_the_first_week() -> None:
    m = Marks(D, D - timedelta(20), D - timedelta(28), 40000, 14000)
    coming = [planned(D + timedelta(4), 6000)]
    done = [DoneRun(D, 8000), DoneRun(D + timedelta(1), 7000)]
    assert check(m, coming, P, done[:1]) == []
    (violation,) = check(m, coming, P, done)
    assert violation.guard is Guard.WEEKLY_VOLUME
    assert "15 km déjà courus" in violation.message
    assert check(m, [], P, [DoneRun(D, 30000)]) == []  # nothing left to change


def test_the_comeback_of_a_mode_reprise_is_found_in_the_runs() -> None:
    runs = [D - timedelta(60), D - timedelta(40), D - timedelta(38), D]
    assert comeback_of(D - timedelta(39), runs, P) == D - timedelta(40)
    assert comeback_of(D - timedelta(42), runs, P) == D - timedelta(40)
    assert comeback_of(D - timedelta(39), runs[:1], P) is None
