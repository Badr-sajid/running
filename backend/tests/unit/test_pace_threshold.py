from datetime import UTC, date, datetime

import pytest

from running.domain.pace_threshold import (
    Effort,
    Estimate,
    ImplausibleThreshold,
    NoEstimate,
    Origin,
    ThresholdStatus,
    ThresholdVersion,
    bootstrap,
    check_plausible,
    critical_speed,
    estimate,
    in_force,
)
from running.domain.parameters import Parameters

TODAY = date(2026, 12, 27)
P = Parameters()


def test_critical_speed_is_the_slope_of_distance_on_time() -> None:
    # 4 m/s plus a fixed reserve of 200 m: CS is exactly 4 m/s.
    points = [(t, 4 * t + 200) for t in (200, 700, 1200)]

    assert critical_speed(points) == pytest.approx(4.0)


def test_the_estimate_uses_the_best_effort_per_distance() -> None:
    efforts = [
        Effort(date(2026, 12, 1), 3000, 700, "gap"),
        Effort(date(2026, 12, 10), 3000, 690, "gap"),  # the best 3 km
        Effort(date(2026, 11, 20), 5000, 1200, "gap"),
    ]

    result = estimate(efforts, TODAY, P, 112)

    assert isinstance(result, Estimate)
    assert result.s_per_km == round(1000 / (2000 / 510))  # 255 s/km
    assert result.basis == "gap"
    assert result.reason == (
        "Vitesse critique sur 2 distances des 16 dernières semaines (3 km, 5 km)."
    )


def test_without_any_gap_the_series_is_raw_pace_and_says_so() -> None:
    efforts = [
        Effort(date(2026, 12, 10), 1609, 380, "real"),
        Effort(date(2026, 12, 11), 5000, 1250, "real"),
    ]

    result = estimate(efforts, TODAY, P, 112)

    assert result.basis == "real"
    assert result.reason.endswith("en allure brute (pas de GAP).")
    assert "1 mile" in result.reason


def test_gap_and_raw_pace_are_never_mixed() -> None:
    efforts = [
        Effort(date(2026, 12, 10), 3000, 690, "gap"),
        Effort(date(2026, 12, 11), 5000, 1200, "real"),
    ]

    assert isinstance(estimate(efforts, TODAY, P, 112), NoEstimate)


def test_one_distance_is_not_enough() -> None:
    result = estimate([Effort(date(2026, 12, 10), 5000, 1200, "gap")], TODAY, P, 112)

    assert result == NoEstimate(
        "1 distance(s) exploitable(s) sur les 16 dernières semaines : il en faut 2."
    )


def test_bootstrap_widens_to_twelve_months_then_gives_up() -> None:
    old = [
        Effort(date(2026, 6, 1), 3000, 690, "gap"),
        Effort(date(2026, 5, 1), 10000, 2600, "gap"),
    ]

    widened = bootstrap(old, TODAY, P)
    assert isinstance(widened, Estimate)
    assert "12 derniers mois" in widened.reason
    assert isinstance(bootstrap([], TODAY, P), NoEstimate)


@pytest.mark.parametrize("value", [149, 601])
def test_implausible_values_are_refused(value: int) -> None:
    with pytest.raises(ImplausibleThreshold):
        check_plausible(value, P)


def version(s: int, effective: date | None, confirmed_hour: int, status="confirmed"):
    return ThresholdVersion(
        s,
        s,
        Origin.MANUAL,
        ThresholdStatus(status),
        "",
        date(2026, 12, 1),
        effective,
        datetime(2026, 12, 1, confirmed_hour, tzinfo=UTC),
    )


def test_in_force_is_the_latest_effective_then_the_latest_confirmed() -> None:
    versions = [
        version(260, date(2026, 12, 1), 8),
        version(250, date(2026, 12, 20), 8),
        version(255, date(2026, 12, 20), 9),  # same day, confirmed later
        version(240, date(2026, 12, 28), 8),  # not yet in force
        version(230, date(2026, 12, 25), 8, status="rejected"),
    ]

    assert in_force(versions, TODAY).s_per_km == 255
    assert in_force(versions, date(2026, 11, 30)) is None
