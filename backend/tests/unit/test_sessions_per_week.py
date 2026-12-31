"""The number of Séances chosen in the Objectif is a target (Badr, 2026-12-31)."""

from datetime import date, timedelta

from running.domain.guards import (
    DoneRun,
    Guard,
    PlannedSession,
    Preferences,
    sessions_per_week,
)
from running.domain.parameters import Parameters
from running.domain.session import SessionType

P = Parameters()
MON = date(2027, 1, 4)  # a Monday
# Tuesday, Wednesday, Friday, Saturday, Sunday; the long run on Sunday; 4 a week.
FOUR = Preferences(frozenset({1, 2, 4, 5, 6}), 6, (), 4)
HISTORY = [DoneRun(MON - timedelta(days=d), 8000) for d in (2, 4, 6, 9, 11, 13)]


def week(monday: date, days: tuple[int, ...], metres: int = 8000):
    return [
        PlannedSession(monday + timedelta(days=d), SessionType.EASY, metres, 2400)
        for d in days
    ]


def judge(planned, prefs=FOUR, last=MON + timedelta(weeks=3, days=6), **kw):
    return sessions_per_week(HISTORY, planned, prefs, P, MON, last, **kw)


def test_a_full_week_holds_the_number_chosen() -> None:
    # The same volume on 3 days: not a light week, one Séance short.
    plan = week(MON, (1, 2, 4, 6)) + week(MON + timedelta(weeks=1), (1, 4, 6), 11000)
    plan += week(MON + timedelta(weeks=2), (1, 2, 4, 6))
    plan += week(MON + timedelta(weeks=3), (1, 2, 4, 6))
    (v,) = judge(plan)
    assert v.guard is Guard.MAX_SESSIONS
    assert v.message == "Semaine du 11/01 : 3 séances au lieu de 4 demandées."


def test_four_a_week_passes() -> None:
    plan = [s for w in range(4) for s in week(MON + timedelta(weeks=w), (1, 2, 4, 6))]
    assert judge(plan) == []


def test_a_light_week_may_hold_one_fewer() -> None:
    plan = week(MON, (1, 2, 4, 6)) + week(MON + timedelta(weeks=1), (1, 2, 4, 6))
    plan += week(MON + timedelta(weeks=2), (1, 4, 6), metres=6000)  # 18 of 32 km
    plan += week(MON + timedelta(weeks=3), (1, 2, 4, 6))
    assert judge(plan) == []


def test_a_short_first_week_may_hold_one_fewer() -> None:
    thursday = MON + timedelta(days=3)  # Friday, Saturday, Sunday left
    plan = week(MON, (4, 6)) + week(MON + timedelta(weeks=1), (1, 2, 4, 6))
    (v,) = sessions_per_week(
        HISTORY, plan, FOUR, P, thursday, MON + timedelta(weeks=1, days=6)
    )
    assert v.message == (
        "Semaine du 04/01 : 2 séances au lieu de 4 demandées "
        "(3 au moins cette semaine)."
    )
    plan = week(MON, (4, 5, 6)) + week(MON + timedelta(weeks=1), (1, 2, 4, 6))
    assert (
        sessions_per_week(
            HISTORY, plan, FOUR, P, thursday, MON + timedelta(weeks=1, days=6)
        )
        == []
    )


def test_an_unavailability_leaves_as_many_as_possible() -> None:
    away = Preferences(FOUR.available_days, 6, ((MON, MON + timedelta(days=4)),), 4)
    plan = week(MON, (5, 6)) + week(MON + timedelta(weeks=1), (1, 2, 4, 6))
    last = MON + timedelta(weeks=1, days=6)
    assert sessions_per_week(HISTORY, plan, away, P, MON, last) == []


def test_the_taper_and_the_race_week_may_hold_one_fewer() -> None:
    race = MON + timedelta(weeks=1, days=6)
    plan = week(MON, (1, 4, 6)) + week(MON + timedelta(weeks=1), (1, 2, 4))
    plan.append(PlannedSession(race, SessionType.RACE, 21097, 5400))
    assert (
        sessions_per_week(
            HISTORY, plan, FOUR, P, MON, race, race_day=race, taper_start=MON
        )
        == []
    )
