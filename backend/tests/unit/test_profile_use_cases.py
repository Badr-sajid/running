from datetime import date, timedelta

import pytest
from support.fakes import ATHLETE, Clock, FakeFacts, FakeStore

from running.application.ports.facts import BestEffort, LoadDay, RestDay
from running.application.runner_profile import (
    ProfileAlreadyValidated,
    ProfileNotValidated,
    profile_view,
    update_profile,
    validate_profile,
)
from running.application.threshold import (
    CORRECTED_BY_YOU,
    ThresholdBeforeProfile,
    bootstrap_threshold,
    correct_threshold,
    threshold_view,
)
from running.domain.pace_threshold import ImplausibleThreshold, ThresholdStatus
from running.domain.runner_profile import InvalidProfile, RunnerProfile

PROFILE = RunnerProfile(
    injuries_current="",
    injuries_past="",
    available_days=frozenset({"tue", "sun"}),
    long_run_day="sun",
    unavailabilities=(),
    timezone="Europe/Paris",
)


def facts() -> FakeFacts:
    facts = FakeFacts()
    facts.cover_since = date(2025, 11, 22)
    facts.efforts = [
        BestEffort("i9", date(2026, 12, 7), 3000, 690, "gap"),
        BestEffort("i8", date(2026, 11, 12), 5000, 1200, "gap"),
        BestEffort("i8", date(2026, 11, 12), 5000, 1260, "real"),
        BestEffort("i7", date(2026, 10, 8), 10000, 2560, "gap"),
    ]
    facts.rest = [
        RestDay(date(2026, 11, 29), 50, 25000),
        RestDay(date(2026, 12, 27), 48, None),
    ]
    facts.load = [LoadDay(date(2026, 12, 27), 40, 32.5, 35.0)]
    return facts


def onboarded(store: FakeStore, clock: Clock, s_per_km: int) -> None:
    bootstrap_threshold(store, facts(), clock, ATHLETE)
    validate_profile(store, clock, ATHLETE, PROFILE, s_per_km)


def test_before_validation_the_view_proposes_the_estimate_with_its_reason() -> None:
    store, clock, f = FakeStore(), Clock(), facts()
    bootstrap_threshold(store, f, clock, ATHLETE)

    view = profile_view(store, f, f, clock, ATHLETE)

    assert view.profile is None
    assert view.proposal.s_per_km == 268
    assert view.proposal.reason.startswith("Vitesse critique sur 3 distances")
    assert [e.distance_m for e in view.records.efforts] == [3000, 5000, 10000]
    assert view.records.basis == "gap"
    assert (view.resting_hr.latest, view.resting_hr.before) == (48, 50)
    assert view.sleep_s.latest == 25000
    assert view.ctl.latest == 32.5
    assert not view.hr_zones.too_few


def test_validating_unchanged_confirms_the_estimate_as_initial() -> None:
    store, clock = FakeStore(), Clock()

    onboarded(store, clock, 268)

    [only] = store.memory.thresholds[ATHLETE]
    assert (only.origin.value, only.status) == ("initial", ThresholdStatus.CONFIRMED)
    assert only.effective_from == date(2026, 12, 27)
    assert store.memory.profiles[ATHLETE].validated_at == clock.now()


def test_validating_another_value_makes_it_manual_and_rejects_the_estimate() -> None:
    store, clock = FakeStore(), Clock()

    onboarded(store, clock, 250)

    estimate, manual = store.memory.thresholds[ATHLETE]
    assert estimate.status is ThresholdStatus.REJECTED
    assert (manual.s_per_km, manual.origin.value) == (250, "manual")
    assert manual.reason == CORRECTED_BY_YOU


def test_no_threshold_no_validation_and_nothing_is_saved() -> None:
    store, clock = FakeStore(), Clock()

    with pytest.raises(InvalidProfile) as refused:
        validate_profile(store, clock, ATHLETE, PROFILE, None)

    assert refused.value.code == "THRESHOLD_REQUIRED"
    assert store.memory.profiles == {}


def test_an_implausible_threshold_rolls_the_profile_back() -> None:
    store, clock = FakeStore(), Clock()

    with pytest.raises(ImplausibleThreshold):
        validate_profile(store, clock, ATHLETE, PROFILE, 700)


def test_a_profile_is_validated_once() -> None:
    store, clock = FakeStore(), Clock()
    onboarded(store, clock, 268)

    with pytest.raises(ProfileAlreadyValidated):
        validate_profile(store, clock, ATHLETE, PROFILE, 268)


def test_an_update_keeps_the_validation_time() -> None:
    store, clock = FakeStore(), Clock()
    with pytest.raises(ProfileNotValidated):
        update_profile(store, clock, ATHLETE, PROFILE)
    onboarded(store, clock, 268)
    validated = store.memory.profiles[ATHLETE].validated_at

    update_profile(
        store,
        clock,
        ATHLETE,
        PROFILE.__class__(**{**PROFILE.__dict__, "injuries_current": "Mollet"}),
    )

    saved = store.memory.profiles[ATHLETE]
    assert (saved.injuries_current, saved.validated_at) == ("Mollet", validated)


def test_correct_is_in_force_at_once_and_kept_in_history() -> None:
    store, clock = FakeStore(), Clock()
    with pytest.raises(ThresholdBeforeProfile):
        correct_threshold(store, clock, ATHLETE, 250)
    onboarded(store, clock, 268)

    clock.instant += timedelta(minutes=5)  # same day, later
    correct_threshold(store, clock, ATHLETE, 252)

    view = threshold_view(store, clock, ATHLETE)
    assert view.in_force.s_per_km == 252
    assert [v.s_per_km for v in view.history] == [252, 268]
    assert (view.min_s_per_km, view.max_s_per_km) == (150, 600)


def test_without_enough_efforts_there_is_no_estimate_and_it_says_why() -> None:
    store, clock, f = FakeStore(), Clock(), FakeFacts()
    bootstrap_threshold(store, f, clock, ATHLETE)

    view = profile_view(store, f, f, clock, ATHLETE)

    assert store.memory.thresholds == {}
    assert view.proposal.s_per_km is None
    assert "il en faut 2" in view.proposal.reason


def test_the_fatigue_follow_up_counts_the_days_of_its_ligne_de_base() -> None:
    """Story 8.1: 12 measured days out of 28, the signal is not used (UX-DR12)."""
    store, clock, f = FakeStore(), Clock(), facts()
    today = date(2026, 12, 27)
    f.rest = [
        RestDay(today - timedelta(days=7 + i), 50 + i % 3, 27000) for i in range(12)
    ]
    view = profile_view(store, f, f, clock, ATHLETE)
    hr, sleep = view.signals
    assert (hr.days, hr.needed, hr.ready) == (12, 28, False)
    assert (sleep.days, sleep.ready) == (12, False)
    assert view.observation_only
