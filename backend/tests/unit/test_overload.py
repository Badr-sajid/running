"""The overload detector (stories 8.1, 8.2): Ligne de base, signals, decision."""

import dataclasses
from datetime import date, timedelta

import pytest

from running.application.ports.facts import RestDay
from running.domain.feeling import Feeling
from running.domain.overload import (
    RESTING_HR,
    SLEEP,
    objective_signals,
    overload_decision,
)
from running.domain.parameters import Parameters

P = Parameters()
TODAY = date(2027, 3, 1)


def history(days: int, hr=(50, 54), sleep=(7 * 3600, 8 * 3600), recent=None):
    """`days` days before the last 7, alternating two values; then the last 7."""
    rows = []
    start = TODAY - timedelta(days=6 + days)
    for i in range(days):
        rows.append((start + timedelta(days=i), hr[i % 2], sleep[i % 2]))
    for i in range(7):
        day = TODAY - timedelta(days=6 - i)
        rows.append((day, *(recent or (52, 7 * 3600 + 1800))))
    return rows


def test_28_days_give_a_mean_and_its_own_variability():
    hr, sleep = objective_signals(history(28), TODAY, P)
    assert (hr.name, sleep.name) == (RESTING_HR, SLEEP)
    assert hr.days == 28 and hr.ready
    assert hr.mean == 52 and hr.spread == 2
    assert hr.recent == 52 and hr.gap == 0
    assert sleep.mean == 7.5 * 3600 and sleep.spread == 1800


def test_12_days_are_counted_and_the_signal_is_not_used():
    hr, sleep = objective_signals(history(12), TODAY, P)
    assert (hr.days, hr.needed) == (12, 28)
    assert not hr.ready and hr.gap is None and not hr.degraded(P)
    assert not sleep.ready


def test_missing_days_are_left_out_never_zeros():
    rows = history(28)
    # Three of the last 7 days without a measure: the mean keeps the 4 others.
    for i in (-1, -2, -3):
        day, _, _ = rows[i]
        rows[i] = (day, None, None)
    rows[-4] = (rows[-4][0], 60, 6 * 3600)
    hr, sleep = objective_signals(rows, TODAY, P)
    assert hr.recent == pytest.approx((52 * 3 + 60) / 4)
    assert sleep.recent == pytest.approx((7.5 * 3 + 6) * 3600 / 4)
    # Fewer than 4 measured days: no recent mean, the signal stays out.
    rows[-4] = (rows[-4][0], None, None)
    hr, _ = objective_signals(rows, TODAY, P)
    assert hr.recent is None and not hr.ready


def test_a_higher_resting_hr_and_a_shorter_sleep_are_the_worse_side():
    hr, sleep = objective_signals(history(28, recent=(56, 6 * 3600 + 1800)), TODAY, P)
    assert hr.gap == 2 and hr.degraded(P)
    assert sleep.gap == 2 and sleep.degraded(P)
    hr, sleep = objective_signals(history(28, recent=(48, 9 * 3600)), TODAY, P)
    assert hr.gap < 0 and sleep.gap < 0
    assert not hr.degraded(P) and not sleep.degraded(P)


def test_no_sleep_from_intervals_leaves_that_signal_out():
    rows = [(d, hr, None) for d, hr, _ in history(28, recent=(56, 0))]
    hr, sleep = objective_signals(rows, TODAY, P)
    assert hr.degraded(P)
    assert sleep.days == 0 and not sleep.ready


def test_only_resting_hr_and_sleep_are_read():
    """NFR10: HRV, sleep stages and scores never reach the detector."""
    assert [f.name for f in dataclasses.fields(RestDay)] == [
        "day",
        "resting_hr",
        "sleep_s",
    ]


HARD = Feeling.HARD


def signals(gap_hr: int = 56, sleep: int = 7 * 3600 + 1800):
    return objective_signals(history(28, recent=(gap_hr, sleep)), TODAY, P)


def test_three_hard_runs_and_a_degraded_signal_make_an_episode():
    feelings = [("a", Feeling.EASY), ("b", HARD), ("c", HARD), ("d", HARD)]
    decision = overload_decision(feelings, signals(), P)
    assert decision is not None
    assert decision.hard_runs == ("b", "c", "d")
    assert [s.name for s in decision.degraded] == [RESTING_HR]
    assert not decision.firm
    both = overload_decision(feelings, signals(56, 6 * 3600 + 1800), P)
    assert both is not None and both.firm


def test_hard_runs_alone_or_a_signal_alone_make_nothing():
    calm = signals(52)
    assert overload_decision([("a", HARD), ("b", HARD), ("c", HARD)], calm, P) is None
    broken = [("a", HARD), ("b", Feeling.NORMAL), ("c", HARD), ("d", HARD)]
    assert overload_decision(broken, signals(), P) is None
    assert overload_decision([("a", HARD), ("b", HARD)], signals(), P) is None
