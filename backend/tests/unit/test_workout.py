from datetime import date
from uuid import UUID

import pytest

from running.domain.workout import HrZones, PaceRange, Repeat, Step, StepKind, Workout

EASY = HrZones(first=2, last=2)


def test_pace_range_runs_from_fast_to_slow() -> None:
    with pytest.raises(ValueError):
        PaceRange(low=280, high=270)


def test_hr_zones_start_at_zone_one() -> None:
    with pytest.raises(ValueError):
        HrZones(first=0, last=2)


def test_step_needs_a_duration_or_a_distance() -> None:
    with pytest.raises(ValueError):
        Step(kind=StepKind.ACTIVE, target=EASY)


def test_step_cannot_have_both_duration_and_distance() -> None:
    with pytest.raises(ValueError):
        Step(kind=StepKind.ACTIVE, target=EASY, duration_s=600, distance_m=1000)


def test_step_amount_is_positive() -> None:
    with pytest.raises(ValueError):
        Step(kind=StepKind.ACTIVE, target=EASY, duration_s=0)


def test_repeat_runs_at_least_twice() -> None:
    step = Step(kind=StepKind.ACTIVE, target=EASY, duration_s=60)

    with pytest.raises(ValueError):
        Repeat(count=1, steps=(step,))


def test_workout_needs_a_block() -> None:
    with pytest.raises(ValueError):
        Workout(id=UUID(int=1), day=date(2027, 1, 5), name="Vide", blocks=())
