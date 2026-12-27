from running.domain.laps import Lap, flatten, pair
from running.domain.workout import HrZones, PaceRange, Repeat, Step, StepKind

EASY = HrZones(1, 2)
WARMUP = Step(StepKind.WARMUP, EASY, duration_s=900)
FAST = Step(StepKind.ACTIVE, PaceRange(270, 280), distance_m=1000)
REST = Step(StepKind.RECOVERY, HrZones(1, 1), duration_s=120)
BLOCKS = (WARMUP, Repeat(2, (FAST, REST)))


def test_flatten_writes_each_repeat_out() -> None:
    assert flatten(BLOCKS) == (WARMUP, FAST, REST, FAST, REST)


def test_laps_that_follow_the_blocs_are_paired_in_order() -> None:
    laps = [
        Lap(900, 2500),
        Lap(276, 1002.4),
        Lap(120, 287),
        Lap(275, 998.7),
        Lap(121, 290),
    ]

    assert pair(BLOCKS, laps) == list(zip(flatten(BLOCKS), laps, strict=True))


def test_a_missing_lap_pairs_nothing() -> None:
    assert pair(BLOCKS, [Lap(900, 2500), Lap(276, 1000)]) is None


def test_a_lap_off_its_bloc_pairs_nothing() -> None:
    laps = [
        Lap(900, 2500),
        Lap(276, 1002),
        Lap(120, 287),
        Lap(300, 1100),
        Lap(120, 290),
    ]

    assert pair(BLOCKS, laps) is None


def test_pace_comes_from_time_and_distance() -> None:
    assert Lap(275, 1000).pace_s_per_km == 275
    assert Lap(10, 0).pace_s_per_km is None
