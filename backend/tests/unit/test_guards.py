"""Story 3.2: protected from increases that are too steep (FR-5, AD-12, AR36)."""

from dataclasses import replace
from datetime import date, timedelta

from running.domain.guards import (
    DoneRun,
    Guard,
    PlannedSession,
    Preferences,
    check,
    light_weeks,
    run_cap,
    weekly_volume,
    weekly_volumes,
)
from running.domain.parameters import Parameters
from running.domain.session import SessionType

P = Parameters()
MON = date(2027, 1, 4)  # a Monday
EVERY_DAY = Preferences(frozenset(range(7)), 6, (), 7)


def session(day: date, metres: int, kind: SessionType = SessionType.EASY):
    return PlannedSession(day=day, kind=kind, distance_m=metres, duration_s=3600)


def test_exactly_115_percent_passes_and_one_metre_more_is_refused() -> None:
    done = [DoneRun(MON - timedelta(days=10), 20000)]

    assert run_cap(done, [session(MON, 23000)], P) == []
    (violation,) = run_cap(done, [session(MON, 23001, SessionType.LONG)], P)
    assert violation.guard is Guard.RUN_CAP
    assert violation.message == (
        "Sortie longue à 23 km : +15,0 % au lieu de 15 % max (23 km au plus)."
    )


def test_the_cap_names_the_gap() -> None:
    done = [DoneRun(MON - timedelta(days=3), 20000)]
    (violation,) = run_cap(done, [session(MON, 24000, SessionType.LONG)], P)
    assert violation.message == (
        "Sortie longue à 24 km : +20 % au lieu de 15 % max (23 km au plus)."
    )


def test_the_window_holds_the_30_days_before_and_counts_planned_sessions() -> None:
    old = [DoneRun(MON - timedelta(days=31), 30000)]  # out of the window
    recent = [DoneRun(MON - timedelta(days=5), 10000)]
    plan = [session(MON, 11500), session(MON + timedelta(days=7), 13225)]

    assert run_cap(old + recent, plan, P) == []
    assert run_cap(recent, [session(MON, 11501)], P) != []


def test_the_race_is_exempt_from_the_cap() -> None:
    done = [DoneRun(MON - timedelta(days=3), 20000)]
    assert run_cap(done, [session(MON, 42195, SessionType.RACE)], P) == []


def test_done_and_planned_combine_by_week_monday_to_sunday() -> None:
    done = [DoneRun(MON - timedelta(days=1), 5000), DoneRun(MON, 8000)]
    plan = [session(MON + timedelta(days=6), 10000)]

    assert weekly_volumes(done, plan) == {
        MON - timedelta(days=7): 5000,
        MON: 18000,
    }


def test_a_week_above_110_percent_of_the_last_normal_week_is_refused() -> None:
    done = [DoneRun(MON - timedelta(days=7), 40000)]
    assert weekly_volume(done, [session(MON, 44000)], P) == []
    (violation,) = weekly_volume(done, [session(MON, 45000)], P)
    assert violation.guard is Guard.WEEKLY_VOLUME


def test_the_week_after_a_light_week_is_not_penalised() -> None:
    weeks = [40000, 28000, 44000]  # normal, light (70 %), back to +10 %
    plan = [session(MON + timedelta(days=7 * i), v) for i, v in enumerate(weeks)]
    done = [DoneRun(MON - timedelta(days=7), 40000)]

    assert weekly_volume(done, plan, P) == []
    assert light_weeks(weekly_volumes(done, plan), P) == {MON + timedelta(days=7)}


def test_preferences_are_respected() -> None:
    prefs = Preferences(frozenset({1, 3, 6}), 6, ((MON, MON + timedelta(days=2)),), 2)
    plan = [
        session(MON + timedelta(days=1), 8000),  # Tuesday, but unavailable period
        session(MON + timedelta(days=2), 8000),  # Wednesday: not an available day
        session(MON + timedelta(days=3), 15000, SessionType.LONG),  # not Sunday
        session(MON + timedelta(days=6), 8000),  # a third Séance this week
    ]
    found = {v.guard for v in check([], plan, prefs, P)}
    assert found - {Guard.RUN_CAP, Guard.WEEKLY_VOLUME} == {
        Guard.UNAVAILABILITY,
        Guard.AVAILABLE_DAYS,
        Guard.LONG_RUN_DAY,
        Guard.MAX_SESSIONS,
    }


def test_two_sessions_on_one_day_and_a_session_on_race_day_are_refused() -> None:
    done = [DoneRun(MON - timedelta(days=2), 10000)]
    race_day = MON + timedelta(days=6)
    plan = [session(MON, 8000), session(MON, 6000), session(race_day, 5000)]

    guards = {v.guard for v in check(done, plan, EVERY_DAY, P, race_day)}
    assert {Guard.ONE_PER_DAY, Guard.RACE_DAY} <= guards


def test_without_history_the_history_guards_can_be_turned_off_alone() -> None:
    """An account with no recent run: every Séance has no reference, so the two
    history guards refuse it; turned off, the guards of the choices still hold."""
    planned = [
        session(MON + timedelta(days=1), 8000),
        session(MON + timedelta(days=1), 6000),
    ]
    kinds = {v.guard for v in check([], planned, EVERY_DAY, P)}
    assert Guard.RUN_CAP in kinds

    off = {
        v.guard for v in check([], planned, EVERY_DAY, replace(P, history_guards=False))
    }
    assert Guard.RUN_CAP not in off and Guard.WEEKLY_VOLUME not in off
    assert Guard.ONE_PER_DAY in off  # two Séances the same day: still refused
