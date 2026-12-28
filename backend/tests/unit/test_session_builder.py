"""Story 3.1: Séances with exact paces (FR-9, FR-21, AD-8, AD-9, ADR 0005)."""

import pytest

from running.domain.hr_zones import to_five
from running.domain.intensity import (
    GenerationRefused,
    IntensityRef,
    PaceBand,
    approx_pace,
    daniels_pace,
    goal_pace,
    pace_zone,
    pace_zone_of,
)
from running.domain.parameters import Parameters
from running.domain.session import (
    SENSATIONS,
    InvalidSkeleton,
    PlannedRepeat,
    PlannedStep,
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
    build,
    planned_distance_m,
    planned_duration_s,
    to_published,
)
from running.domain.workout import HrZones, PaceRange, StepKind

P = Parameters()
ZONES = to_five((130, 145, 158, 170, 185))
SETTINGS = Settings(
    threshold_s_per_km=265,
    parameters=P,
    hr_zones=ZONES,
    goal=goal_pace(3 * 3600 + 29 * 60, 42195, P),
)
R = IntensityRef


def km(n: float) -> Volume:
    return Volume(round(n * 1000), VolumeUnit.METRES)


# The examples of ADR 0005, for a threshold of 4:25 /km, validated by Badr.
@pytest.mark.parametrize(
    ("ref", "low", "high"),
    [
        (R.E, 327, 358),
        (R.M, 279, 288),
        (R.T, 260, 270),
        (R.I, 243, 250),
        (R.R, 225, 232),
    ],
)
def test_daniels_paces_match_the_validated_table(
    ref: IntensityRef, low: int, high: int
) -> None:
    assert daniels_pace(ref, 265, P) == PaceBand(low, high)


@pytest.mark.parametrize(
    ("zone", "low", "high"),
    [(1, 340, 408), (2, 301, 340), (3, 279, 301), (4, 262, 279), (5, 230, 262)],
)
def test_pace_zones_match_the_validated_table(zone: int, low: int, high: int) -> None:
    assert pace_zone(zone, 265, P) == PaceBand(low, high)


def test_pace_zones_follow_each_other_without_gap() -> None:
    for zone in range(1, 5):
        assert pace_zone(zone, 300, P).low == pace_zone(zone + 1, 300, P).high


def test_a_pace_falls_in_its_zone() -> None:
    assert pace_zone_of(330, 265, P) == 2
    assert pace_zone_of(245, 265, P) == 5
    assert pace_zone_of(500, 265, P) == 1


def test_race_pace_is_time_over_distance_widened_by_a_parameter() -> None:
    # 3 h 29 on a marathon: 297 s/km, ± 3 s/km, whatever the distance.
    assert goal_pace(12540, 42195, P) == PaceBand(294, 300)
    assert goal_pace(1500, 5000, P) == PaceBand(297, 303)


def test_display_value_is_the_middle_rounded_to_five_seconds() -> None:
    assert PaceBand(301, 340).display() == 320


def test_the_builder_always_gives_the_same_blocks() -> None:
    first = build(SessionType.INTERVAL, km(5), R.I, SETTINGS)
    assert first == build(SessionType.INTERVAL, km(5), R.I, SETTINGS)


def test_an_interval_session_targets_pace_for_fractions_and_hr_for_the_rest() -> None:
    warmup, fractions, cooldown = build(SessionType.INTERVAL, km(5), R.I, SETTINGS)

    assert isinstance(warmup, PlannedStep) and warmup.hr is not None
    assert isinstance(fractions, PlannedRepeat) and fractions.count == 5
    fast, jog = fractions.steps
    assert fast.pace == PaceBand(243, 250) and fast.distance_m == 1000
    assert jog.hr is not None and jog.kind is StepKind.RECOVERY
    assert isinstance(cooldown, PlannedStep) and cooldown.kind is StepKind.COOLDOWN


@pytest.mark.parametrize(
    ("kind", "ref"),
    [
        (SessionType.EASY, R.Z2),
        (SessionType.LONG, R.E),
        (SessionType.RECOVERY, R.Z1),
    ],
)
def test_easy_sessions_are_one_block_targeted_in_heart_rate(
    kind: SessionType, ref: IntensityRef
) -> None:
    (step,) = build(kind, km(10), ref, SETTINGS)
    assert isinstance(step, PlannedStep)
    assert step.pace is None and step.hr is not None


@pytest.mark.parametrize(
    ("kind", "ref"),
    [
        (SessionType.TEMPO, R.M),
        (SessionType.THRESHOLD, R.T),
        (SessionType.RACE_PACE, R.GOAL),
    ],
)
def test_continuous_fast_sessions_target_pace_between_warmup_and_cooldown(
    kind: SessionType, ref: IntensityRef
) -> None:
    warmup, main, cooldown = build(kind, km(6), ref, SETTINGS)
    assert isinstance(main, PlannedStep) and main.pace is not None
    assert isinstance(warmup, PlannedStep) and warmup.hr is not None
    assert isinstance(cooldown, PlannedStep) and cooldown.hr is not None


def test_every_block_has_a_single_target() -> None:
    with pytest.raises(ValueError):
        PlannedStep(
            kind=StepKind.ACTIVE,
            ref=R.T,
            pace=PaceBand(260, 270),
            hr=None,
        )


def test_a_reference_the_type_does_not_take_is_refused() -> None:
    with pytest.raises(InvalidSkeleton):
        build(SessionType.EASY, km(8), R.I, SETTINGS)


def test_heart_rate_ranges_come_from_the_zones_in_bpm() -> None:
    (step,) = build(SessionType.EASY, km(8), R.Z2, SETTINGS)
    assert step.hr is not None  # type: ignore[union-attr]
    assert (step.hr.low, step.hr.high) == (131, 145)  # type: ignore[union-attr]


def test_fewer_than_five_hr_zones_refuse_generation() -> None:
    settings = Settings(265, P, to_five((140, 160, 175)))
    with pytest.raises(GenerationRefused) as refused:
        build(SessionType.EASY, km(8), R.Z2, settings)
    assert refused.value.code == "HR_ZONES_TOO_FEW"


def test_the_approximate_pace_of_hr_zone_two_is_pace_zone_two() -> None:
    assert approx_pace(2, 265, P) == pace_zone(2, 265, P)


def test_planned_distance_and_duration_come_from_the_code() -> None:
    blocks = build(SessionType.THRESHOLD, km(6), R.T, SETTINGS)
    # warm-up 15 min ≈ zones 1-2, 6 km at T, cool-down 10 min ≈ zone 1
    assert 9500 < planned_distance_m(blocks, SETTINGS) < 10500
    assert planned_duration_s(blocks, SETTINGS) == 900 + 6 * 265 + 600


def test_every_reference_has_expected_sensations() -> None:
    assert set(SENSATIONS) == set(IntensityRef)


def test_published_blocks_carry_absolute_paces_and_intervals_zones() -> None:
    warmup, fractions, _ = to_published(
        build(SessionType.INTERVAL, km(4), R.I, SETTINGS)
    )
    assert warmup.target == HrZones(1, 2)  # type: ignore[union-attr]
    assert fractions.steps[0].target == PaceRange(243, 250)  # type: ignore[union-attr]
