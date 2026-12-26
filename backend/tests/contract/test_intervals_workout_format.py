import json
from pathlib import Path

import pytest

from running.adapters.intervals.workout_format import (
    UnreadableWorkout,
    from_workout_doc,
    to_description,
)
from running.domain.workout import HrZones, PaceRange, Repeat, Step, StepKind

# Recorded on the intervals.icu test account on 2026-12-26: the description we sent
# and the workout_doc parsed from it. Synthetic workout, no personal data.
RECORDED = json.loads(
    (Path(__file__).parents[1] / "fixtures/intervals/workout_format.json").read_text()
)

BLOCKS = (
    Step(kind=StepKind.WARMUP, target=HrZones(2, 2), duration_s=900),
    Repeat(
        count=5,
        steps=(
            Step(kind=StepKind.ACTIVE, target=PaceRange(270, 280), distance_m=1000),
            Step(kind=StepKind.RECOVERY, target=HrZones(1, 1), duration_s=90),
        ),
    ),
    Repeat(
        count=3,
        steps=(
            Step(kind=StepKind.ACTIVE, target=PaceRange(245, 255), distance_m=400),
            Step(kind=StepKind.RECOVERY, target=HrZones(1, 2), duration_s=120),
        ),
    ),
    Step(kind=StepKind.COOLDOWN, target=HrZones(1, 1), duration_s=600),
)


def test_description_is_the_text_intervals_accepted() -> None:
    assert to_description(BLOCKS) == RECORDED["description"]


def test_parsed_workout_doc_reads_back_as_the_same_blocks() -> None:
    assert from_workout_doc(RECORDED["workout_doc"]) == BLOCKS


def test_distance_step_ignores_the_estimated_duration() -> None:
    doc = {
        "steps": [
            {
                "pace": {"start": 270, "end": 280, "units": "secs/km"},
                "distance": 1000,
                "duration": 275,
                "intensity": "active",
            }
        ]
    }

    (step,) = from_workout_doc(doc)

    assert step == Step(
        kind=StepKind.ACTIVE, target=PaceRange(270, 280), distance_m=1000
    )


def test_percent_heart_rate_is_refused() -> None:
    doc = {
        "steps": [
            {
                "hr": {"start": 75, "end": 80, "units": "%hr"},
                "duration": 600,
                "intensity": "active",
            }
        ]
    }

    with pytest.raises(UnreadableWorkout):
        from_workout_doc(doc)


def test_step_without_target_is_refused() -> None:
    with pytest.raises(UnreadableWorkout):
        from_workout_doc({"steps": [{"duration": 600, "intensity": "active"}]})
