"""The intervals.icu adapter against responses recorded on the test account."""

import base64
import json

import pytest
from support.calendar_contract import TEST_WORKOUT, CalendarContract
from support.fake_intervals import KEY, RECORDED, FakeIntervals, make_calendar

from running.adapters.intervals.calendar import IntervalsCalendar
from running.application.ports.calendar import CalendarUnavailable


class TestIntervalsCalendarContract(CalendarContract):
    @pytest.fixture
    def calendar(self) -> IntervalsCalendar:
        return make_calendar(FakeIntervals().transport)


def test_upsert_sends_the_workout_by_external_id_with_the_api_key() -> None:
    server = FakeIntervals()

    make_calendar(server.transport).upsert(TEST_WORKOUT)

    (request,) = server.requests
    assert request.method == "POST"
    assert request.url.path == "/api/v1/athlete/0/events/bulk"
    assert request.url.params["upsert"] == "true"
    token = base64.b64encode(f"API_KEY:{KEY}".encode()).decode()
    assert request.headers["Authorization"] == f"Basic {token}"
    assert json.loads(request.content) == [
        {
            "category": "WORKOUT",
            "type": "Run",
            "external_id": str(TEST_WORKOUT.id),
            "start_date_local": "2027-01-05T00:00:00",
            "name": "Séance de test",
            "description": RECORDED[1]["description"],
        }
    ]


def test_delete_targets_only_the_external_id() -> None:
    server = FakeIntervals()
    calendar = make_calendar(server.transport)
    calendar.upsert(TEST_WORKOUT)

    calendar.delete(TEST_WORKOUT.id)

    assert json.loads(server.requests[-1].content) == [
        {"external_id": str(TEST_WORKOUT.id)}
    ]
    assert [e["name"] for e in server.events] == ["Événement témoin"]


def test_two_events_with_one_external_id_are_reported() -> None:
    server = FakeIntervals()
    calendar = make_calendar(server.transport)
    calendar.upsert(TEST_WORKOUT)
    server.events.append(dict(server.events[-1], id=9999))

    with pytest.raises(CalendarUnavailable):
        calendar.get(TEST_WORKOUT.id)


def test_all_events_lists_events_of_every_category() -> None:
    server = FakeIntervals()

    events = make_calendar(server.transport).all_events()

    assert [e["name"] for e in events] == ["Événement témoin"]
    assert "category" not in server.requests[-1].url.params
