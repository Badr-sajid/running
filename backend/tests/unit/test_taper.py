"""Story 5.2: the taper before an Épreuve."""

from datetime import date, timedelta

from running.domain.guards import Guard, PlannedSession
from running.domain.parameters import Parameters
from running.domain.session import SessionType
from running.domain.taper import check_taper, taper_from, taper_weeks

P = Parameters()
RACE = date(2027, 4, 11)  # a Sunday
E, T, L = SessionType.EASY, SessionType.THRESHOLD, SessionType.LONG


def week(monday: date, km: tuple[int, int, int, int], quality: bool = True):
    kinds = (E, T if quality else E, E, L)
    return [
        PlannedSession(monday + timedelta(days=d), kind, n * 1000, 0)
        for d, kind, n in zip((1, 3, 5, 6), kinds, km, strict=True)
        if n
    ]


def plan(taper_km: list[tuple[int, int, int, int]], quality=True, weeks=3):
    start = taper_from(RACE, 42195, P)
    sessions = []
    for w in range(weeks, 0, -1):
        sessions += week(start - timedelta(weeks=w), (10, 10, 10, 20))
    for k, km in enumerate(taper_km):
        sessions += week(start + timedelta(weeks=k), km, quality)
    race = PlannedSession(RACE, SessionType.RACE, 42195, 4 * 3600)
    return [s for s in sessions if s.day < RACE] + [race]


def test_the_length_comes_from_the_distance_range() -> None:
    assert taper_weeks(10000, P) == 2
    assert taper_weeks(21097, P) == 2
    assert taper_weeks(42195, P) == 3
    longer = Parameters(taper_weeks_by_distance=((50000, 2), (250000, 4)))
    assert taper_weeks(42195, longer) == 2  # never a marathon rule of its own


def test_a_compliant_taper_passes() -> None:
    sessions = plan([(8, 8, 6, 12), (6, 6, 5, 8), (5, 5, 4, 0)])
    assert check_taper([], sessions, RACE, 42195, P) == []


def test_no_taper_is_rejected_naming_the_guard() -> None:
    sessions = plan([(10, 10, 10, 20)] * 2 + [(10, 10, 10, 0)])
    (v,) = check_taper([], sessions, RACE, 42195, P)
    assert v.guard is Guard.TAPER and "au lieu de 41 à 60 %" in v.message


def test_too_deep_a_taper_is_rejected_too() -> None:
    sessions = plan([(3, 3, 3, 5), (3, 3, 3, 3), (3, 3, 3, 0)])
    assert any(
        "baisse de" in v.message for v in check_taper([], sessions, RACE, 42195, P)
    )


def test_frequency_and_quality_are_kept() -> None:
    fewer = plan([(8, 0, 0, 14), (6, 6, 5, 8), (5, 5, 4, 0)])
    assert any(
        "garde au moins 3 séances" in v.message
        for v in check_taper([], fewer, RACE, 42195, P)
    )
    easy = plan([(8, 8, 6, 12), (6, 6, 5, 8), (5, 5, 4, 0)], quality=False)
    messages = [v.message for v in check_taper([], easy, RACE, 42195, P)]
    assert sum("séance de qualité" in m for m in messages) == 2  # not the race week
