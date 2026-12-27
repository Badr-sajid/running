"""The planned-workout FIT reader against a file built by intervals.icu.

Recorded on the test account on 2026-12-26, with a pace threshold set and run heart-rate
zones 119/149/160/184/194: a synthetic workout, no personal data.
"""

from pathlib import Path
from uuid import UUID

import httpx2

from running.adapters.intervals.calendar import IntervalsCalendar
from running.adapters.intervals.fit import FitStep, planned_steps

FIXTURES = Path(__file__).parents[1] / "fixtures/intervals"
FIT = (FIXTURES / "planned_workout.fit").read_bytes()


def test_steps_carry_absolute_pace_and_heart_rate_in_bpm() -> None:
    assert planned_steps(FIT) == [
        FitStep("warmup", "900 s", "hr 120-149 bpm"),
        FitStep("active", "1000 m", "pace 270-280 s/km"),
        FitStep("recovery", "120 s", "hr 95-119 bpm"),
        FitStep(None, "repeat", "x5"),
        FitStep("cooldown", "600 s", "hr 95-119 bpm"),
    ]


def test_planned_fit_downloads_the_file_of_the_workout_with_our_id() -> None:
    workout_id = UUID("0194f3a1-7c00-7000-8000-00000000c0de")

    def handle(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/api/v1/athlete/0/events":
            other = {"id": 7, "external_id": "someone-else"}
            ours = {"id": 8, "external_id": str(workout_id)}
            return httpx2.Response(200, json=[other, ours])
        if request.url.path == "/api/v1/athlete/0/events/8/download.fit":
            return httpx2.Response(200, content=FIT)
        return httpx2.Response(404)

    calendar = IntervalsCalendar("k", transport=httpx2.MockTransport(handle))

    assert calendar.planned_fit(workout_id) == FIT
    assert calendar.planned_fit(UUID(int=1)) is None
