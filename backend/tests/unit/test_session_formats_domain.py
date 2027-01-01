"""Varied Séances (Badr, 2027-01-01): formats chosen by the LLM inside the types, and
three types with their own rules: hills, strides and a test."""

from datetime import date

import pytest

from running.domain.guards import Guard, PlannedSession, spaced_tests
from running.domain.hr_zones import to_five
from running.domain.intensity import IntensityRef, goal_pace
from running.domain.method import Method, bands
from running.domain.parameters import Parameters
from running.domain.session import (
    DraftBlock,
    DraftStep,
    InvalidSkeleton,
    PlannedRepeat,
    SessionFormat,
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
    band_time,
    build,
    check_format,
    check_structure,
    main_ref,
    main_volume,
    planned_duration_s,
    resolve,
    title,
)
from running.domain.workout import StepKind

P = Parameters()
SETTINGS = Settings(
    threshold_s_per_km=265,
    parameters=P,
    hr_zones=to_five((130, 145, 158, 170, 185)),
    goal=goal_pace(3 * 3600 + 29 * 60, 42195, P),
)
R = IntensityRef
K = StepKind
S, M = VolumeUnit.SECONDS, VolumeUnit.METRES


def step(kind: StepKind, ref: IntensityRef, amount: int, unit=S) -> DraftStep:
    return DraftStep(kind, ref, amount, unit)


WARMUP = DraftBlock(1, (step(K.WARMUP, R.Z2, 900),))
COOLDOWN = DraftBlock(1, (step(K.COOLDOWN, R.Z1, 600),))


def hills(seconds: int = 45, unit=S) -> tuple[DraftBlock, ...]:
    return (
        WARMUP,
        DraftBlock(
            8, (step(K.ACTIVE, R.Z5, seconds, unit), step(K.RECOVERY, R.Z1, 90))
        ),
        COOLDOWN,
    )


def strides(count: int = 6, seconds: int = 20) -> tuple[DraftBlock, ...]:
    return (
        DraftBlock(1, (step(K.ACTIVE, R.E, 2400),)),
        DraftBlock(count, (step(K.ACTIVE, R.R, seconds), step(K.RECOVERY, R.Z1, 60))),
    )


def a_test(seconds: int = 1800) -> tuple[DraftBlock, ...]:
    return (WARMUP, DraftBlock(1, (step(K.ACTIVE, R.T, seconds),)), COOLDOWN)


def test_hills_are_timed_and_guided_by_heart_rate() -> None:
    check_structure(SessionType.HILLS, hills())
    blocks = resolve(SessionType.HILLS, hills(), SETTINGS)
    repeat = next(b for b in blocks if isinstance(b, PlannedRepeat))
    hill = repeat.steps[0]
    assert hill.hr is not None and hill.pace is None
    assert main_ref(SessionType.HILLS, blocks) is R.Z5
    assert main_volume(SessionType.HILLS, blocks, SETTINGS) == Volume(360, S)
    assert title(SessionType.HILLS, Volume(360, S), blocks) == "Côtes 8 × 45 s"


@pytest.mark.parametrize("drafts", [hills(seconds=240), hills(seconds=200, unit=M)])
def test_a_hill_too_long_or_in_metres_is_refused(drafts) -> None:
    with pytest.raises(InvalidSkeleton, match="côtes"):
        check_structure(SessionType.HILLS, drafts)


def test_strides_stay_out_of_the_intensity_budget() -> None:
    check_structure(SessionType.STRIDES, strides())
    blocks = resolve(SessionType.STRIDES, strides(), SETTINGS)
    fast = next(b for b in blocks if isinstance(b, PlannedRepeat)).steps[0]
    assert fast.pace is not None  # a stride targets the R pace
    # Its volume is the footing, not the strides.
    assert main_volume(SessionType.STRIDES, blocks, SETTINGS) == Volume(2400, S)
    counted = band_time(SessionType.STRIDES, blocks, SETTINGS)
    assert R.R not in counted
    assert sum(counted.values()) == planned_duration_s(blocks, SETTINGS)


@pytest.mark.parametrize(
    ("drafts", "why"),
    [(strides(seconds=45), "30 s"), (strides(count=15), "12 au plus")],
)
def test_long_or_many_strides_are_refused(drafts, why) -> None:
    with pytest.raises(InvalidSkeleton, match=why):
        check_structure(SessionType.STRIDES, drafts)


def test_a_test_is_one_effort_left_out_of_the_bands() -> None:
    check_structure(SessionType.TEST, a_test())
    blocks = resolve(SessionType.TEST, a_test(), SETTINGS)
    counted = band_time(SessionType.TEST, blocks, SETTINGS)
    assert R.T not in counted
    assert sum(counted.values()) == 1500  # warm-up and cool-down only
    session = PlannedSession(
        date(2027, 1, 6),
        SessionType.TEST,
        8000,
        3300,
        {k.value: v for k, v in counted.items()},
    )
    assert bands([session], Method.DANIELS, 265, P) == []


@pytest.mark.parametrize(
    "drafts",
    [
        a_test(seconds=120),
        (WARMUP, DraftBlock(3, (step(K.ACTIVE, R.T, 600),)), COOLDOWN),
        (
            WARMUP,
            DraftBlock(1, (step(K.ACTIVE, R.T, 600),)),
            DraftBlock(1, (step(K.ACTIVE, R.I, 300),)),
        ),
    ],
)
def test_a_test_too_short_repeated_or_double_is_refused(drafts) -> None:
    with pytest.raises(InvalidSkeleton, match="test"):
        check_structure(SessionType.TEST, drafts)


def test_tests_are_spaced_and_kept_away_from_the_race() -> None:
    def t(day: date) -> PlannedSession:
        return PlannedSession(day, SessionType.TEST, 8000, 3000)

    assert spaced_tests([t(date(2027, 1, 6)), t(date(2027, 2, 3))], P) == []
    close = spaced_tests([t(date(2027, 1, 6)), t(date(2027, 1, 20))], P)
    assert [v.guard for v in close] == [Guard.TEST]
    before_race = spaced_tests([t(date(2027, 3, 1))], P, race_day=date(2027, 3, 7))
    assert "avant l'Épreuve" in before_race[0].message


def test_a_long_run_may_finish_fast_and_a_threshold_may_progress() -> None:
    finish = (DraftBlock(1, (step(K.ACTIVE, R.E, 4200), step(K.ACTIVE, R.M, 1200))),)
    check_structure(SessionType.LONG, finish)
    blocks = resolve(SessionType.LONG, finish, SETTINGS)
    easy, fast = blocks
    assert easy.hr is not None and fast.pace is not None  # M targets its pace
    progression = (
        WARMUP,
        DraftBlock(
            1,
            (
                step(K.ACTIVE, R.M, 600),
                step(K.ACTIVE, R.Z3, 600),
                step(K.ACTIVE, R.T, 600),
            ),
        ),
        COOLDOWN,
    )
    check_structure(SessionType.THRESHOLD, progression)


def test_a_format_fits_only_its_types() -> None:
    check_format(SessionType.INTERVAL, SessionFormat.PYRAMID)
    check_format(SessionType.EASY, SessionFormat.CLASSIC)
    with pytest.raises(InvalidSkeleton, match="pyramid"):
        check_format(SessionType.LONG, SessionFormat.PYRAMID)


def test_the_title_names_the_format() -> None:
    volume = Volume(3000, M)
    blocks = build(SessionType.INTERVAL, volume, R.I, SETTINGS)
    assert title(
        SessionType.INTERVAL, volume, blocks, SessionFormat.LONG_INTERVALS
    ) == ("VMA longue 3 × 1 km")
    assert title(SessionType.INTERVAL, volume, blocks, SessionFormat.PYRAMID) == (
        "Pyramide 3 km"
    )
    assert title(SessionType.INTERVAL, volume, blocks) == "Fractionné 3 × 1 km"


def test_the_code_builds_plain_hills_strides_and_test() -> None:
    for kind, ref, volume in [
        (SessionType.HILLS, R.Z4, Volume(480, S)),
        (SessionType.STRIDES, R.Z2, Volume(2400, S)),
        (SessionType.TEST, R.T, Volume(1800, S)),
    ]:
        blocks = build(kind, volume, ref, SETTINGS)
        assert main_ref(kind, blocks) is ref
        assert main_volume(kind, blocks, SETTINGS) == volume


def test_every_table_by_type_knows_the_new_types() -> None:
    from running.domain.guards import NAMES
    from running.domain.session import PURPOSES, TITLES

    for table in (NAMES, PURPOSES, TITLES):
        assert set(table) == set(SessionType)
