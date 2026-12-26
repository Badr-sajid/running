"""The Calendar contract on the real intervals.icu test account (AD-19).

Never on the real account. Deselected by default; to run it from backend/:

    set -a; . ./.env; set +a; uv run pytest -m live
"""

import os
from collections.abc import Iterator

import pytest
from support.calendar_contract import OTHER_WORKOUT, TEST_WORKOUT, CalendarContract

from running.adapters.intervals.calendar import IntervalsCalendar

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        "INTERVALS_API_KEY" not in os.environ, reason="INTERVALS_API_KEY is not set"
    ),
]


class TestIntervalsCalendarLive(CalendarContract):
    @pytest.fixture
    def calendar(self) -> Iterator[IntervalsCalendar]:
        with IntervalsCalendar(
            os.environ["INTERVALS_API_KEY"], os.environ.get("INTERVALS_ATHLETE_ID", "0")
        ) as calendar:
            for workout in (TEST_WORKOUT, OTHER_WORKOUT):
                calendar.delete(workout.id)
            yield calendar
            for workout in (TEST_WORKOUT, OTHER_WORKOUT):
                calendar.delete(workout.id)
