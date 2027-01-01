"""Story 3.1: one Séance of each type, to intervals.icu and back, identical.

Recorded on the intervals.icu test account on 2026-12-28 by
tools/record_session_formats.py: synthetic Séances, no personal data.
"""

import json
from pathlib import Path

import pytest

from running.adapters.intervals.workout_format import from_workout_doc, to_description
from running.domain.hr_zones import to_five
from running.domain.intensity import IntensityRef, goal_pace
from running.domain.parameters import Parameters
from running.domain.session import (
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
    build,
    to_published,
)

RECORDED = json.loads(
    (Path(__file__).parents[1] / "fixtures/intervals/session_formats.json").read_text()
)
P = Parameters()
SETTINGS = Settings(
    265, P, to_five((130, 145, 158, 170, 185)), goal_pace(12540, 42195, P)
)


# Added on 2027-01-01 without a new recording: they publish only the step forms the
# others already cover (heart rate alone, a pace repeat with a heart-rate jog).
UNRECORDED = {SessionType.HILLS, SessionType.STRIDES, SessionType.TEST}


def test_every_session_type_was_recorded() -> None:
    assert {r["type"] for r in RECORDED} == set(SessionType) - UNRECORDED


@pytest.mark.parametrize("record", RECORDED, ids=lambda r: f"{r['type']}-{r['ref']}")
def test_a_session_reads_back_with_the_same_blocks_durations_and_targets(
    record: dict,
) -> None:
    amount, unit = record["volume"]
    blocks = to_published(
        build(
            SessionType(record["type"]),
            Volume(amount, VolumeUnit(unit)),
            IntensityRef(record["ref"]),
            SETTINGS,
        )
    )
    assert to_description(blocks) == record["description"]
    assert from_workout_doc(record["workout_doc"]) == blocks
