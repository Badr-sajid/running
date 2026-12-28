"""Calibration of the overload detector (story 8.3): replay, report, new version."""

from datetime import date, timedelta

import pytest
from support.fakes import ATHLETE, Clock, FakeFacts, FakeStore

from running.application import calibration
from running.application.calibration import CalibrationError
from running.application.parameters import current_parameters
from running.application.ports.facts import RestDay

START = date(2026, 8, 1)


def history(sick: list[tuple[int, int]], days: int = 140) -> list[RestDay]:
    """A calm history at 50/54 bpm; during (first, last) day offsets, 60 bpm."""
    rows = []
    for i in range(days):
        hr = (50, 54)[i % 2]
        if any(first <= i <= last for first, last in sick):
            hr = 60
        rows.append(RestDay(START + timedelta(days=i), hr, None))
    return rows


def setup(sick):
    store, clock, facts = FakeStore(), Clock(), FakeFacts()
    facts.rest = history(sick)
    return store, clock, facts


def dated(store, clock, first: int, last: int, kind: str = "sick"):
    return calibration.add_episode(
        store,
        clock,
        ATHLETE,
        START + timedelta(days=first),
        START + timedelta(days=last),
        kind,
    )


def test_periods_are_typed_listed_and_removed():
    store, clock, _ = setup([])
    first = dated(store, clock, 50, 55)
    dated(store, clock, 90, 92, "fatigue")
    assert [e.kind for e in calibration.episodes(store, ATHLETE)] == [
        "sick",
        "fatigue",
    ]
    calibration.remove_episode(store, ATHLETE, first.id)
    assert len(calibration.episodes(store, ATHLETE)) == 1
    with pytest.raises(CalibrationError):
        calibration.remove_episode(store, ATHLETE, first.id)
    with pytest.raises(CalibrationError):
        dated(store, clock, 10, 5)
    with pytest.raises(CalibrationError):
        dated(store, clock, 10, 12, "flu")


def test_the_report_gives_detected_missed_and_false_alerts():
    # Two dated illnesses with a raised resting HR; one more raise nobody dated;
    # and a dated fatigue with nothing in the signals.
    store, clock, facts = setup([(50, 55), (90, 94), (120, 124)])
    dated(store, clock, 50, 55)
    dated(store, clock, 91, 95)
    dated(store, clock, 70, 72, "fatigue")
    report = calibration.try_setting(store, facts, clock, ATHLETE)
    assert [e.starts_on for e in report.detected] == [
        START + timedelta(days=50),
        START + timedelta(days=91),
    ]
    assert [e.kind for e in report.missed] == ["fatigue"]
    [alert] = report.false_alerts
    # The 7-day mean needs a few raised days before it crosses.
    assert START + timedelta(days=120) < alert.first <= START + timedelta(days=124)
    assert report.sleep_days == 0  # no sleep received: the report says it
    assert not report.met  # a false alert


def test_a_setting_that_meets_the_criterion_becomes_a_new_version():
    store, clock, facts = setup([(50, 55), (90, 94)])
    dated(store, clock, 50, 55)
    dated(store, clock, 91, 95)
    dated(store, clock, 70, 72, "fatigue")
    assert calibration.try_setting(store, facts, clock, ATHLETE).met  # 2 of 3
    version = calibration.retain(store, facts, clock, ATHLETE, 1.5)
    with store.transaction() as tx:
        _, parameters = current_parameters(tx, ATHLETE, clock.now())
        assert tx.parameters_version(ATHLETE) == version == 2
    assert parameters.overload_gap_spreads == 1.5
    assert parameters.overload_calibrated
    assert parameters.overload_observation_only  # left by a separate step (8.4)


def test_an_unmet_criterion_or_no_dated_period_keeps_observation_only():
    store, clock, facts = setup([(50, 55)])
    report = calibration.try_setting(store, facts, clock, ATHLETE)
    assert not report.met and report.detected == () and report.missed == ()
    with pytest.raises(CalibrationError) as refused:
        calibration.retain(store, facts, clock, ATHLETE, 1.0)
    assert refused.value.code == "NOT_MET"
    with pytest.raises(CalibrationError) as refused:
        calibration.set_observation(store, clock, ATHLETE, observation_only=False)
    assert refused.value.code == "NOT_CALIBRATED"
    with store.transaction() as tx:
        _, parameters = current_parameters(tx, ATHLETE, clock.now())
        assert tx.parameters_version(ATHLETE) == 1
    assert parameters.overload_observation_only


def test_after_a_retained_calibration_observation_only_can_be_left():
    store, clock, facts = setup([(50, 55)])
    dated(store, clock, 50, 55)
    calibration.retain(store, facts, clock, ATHLETE, 1.0)
    version = calibration.set_observation(store, clock, ATHLETE, observation_only=False)
    with store.transaction() as tx:
        _, parameters = current_parameters(tx, ATHLETE, clock.now())
    assert version == 3 and not parameters.overload_observation_only
