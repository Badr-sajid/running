from datetime import date

import pytest

from running.domain.hr_zones import to_five
from running.domain.runner_profile import (
    InvalidProfile,
    RunnerProfile,
    Unavailability,
    check,
)
from running.domain.trends import trend


def profile(**changes) -> RunnerProfile:
    values = dict(
        injuries_current="",
        injuries_past="Périostite 2024",
        available_days=frozenset({"tue", "thu", "sun"}),
        long_run_day="sun",
        unavailabilities=(),
        timezone="Europe/Paris",
    )
    return RunnerProfile(**(values | changes))


def test_a_complete_profile_is_accepted() -> None:
    assert check(profile()) == profile()


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"available_days": frozenset()}, "NO_AVAILABLE_DAY"),
        ({"available_days": frozenset({"sun", "funday"})}, "UNKNOWN_DAY"),
        ({"long_run_day": "mon"}, "LONG_RUN_DAY_UNAVAILABLE"),
        (
            {"unavailabilities": (Unavailability(date(2027, 1, 5), date(2027, 1, 1)),)},
            "UNAVAILABILITY_ENDS_BEFORE_START",
        ),
        ({"injuries_current": "x" * 2001}, "INJURIES_TOO_LONG"),
        ({"timezone": "Mars/Olympus"}, "UNKNOWN_TIMEZONE"),
    ],
)
def test_an_incomplete_profile_says_why(changes: dict, code: str) -> None:
    with pytest.raises(InvalidProfile) as refused:
        check(profile(**changes))
    assert refused.value.code == code


def test_seven_zones_become_five_by_merging_the_highest() -> None:
    zones = to_five((120, 140, 150, 160, 170, 180, 195))

    assert zones.bounds == (120, 140, 150, 160, 195)
    assert not zones.too_few


def test_three_zones_stay_three_and_are_flagged() -> None:
    zones = to_five((140, 165, 190))

    assert zones.bounds == (140, 165, 190)
    assert zones.too_few


def test_a_trend_compares_with_four_weeks_before_without_interpolating() -> None:
    series = [
        (date(2026, 11, 28), 50.0),
        (date(2026, 12, 10), None),
        (date(2026, 12, 26), 48.0),
        (date(2026, 12, 27), None),
    ]

    result = trend(series, 28)

    assert (result.latest, result.latest_day, result.before) == (
        48.0,
        date(2026, 12, 26),
        50.0,
    )


def test_no_measure_near_four_weeks_before_leaves_it_empty() -> None:
    result = trend([(date(2026, 11, 1), 50.0), (date(2026, 12, 26), 48.0)], 28)

    assert result.before is None
    assert trend([(date(2026, 12, 26), None)], 28).empty
