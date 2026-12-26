"""intervals.icu as recorded on the test account, served through httpx2.MockTransport.

The fake cannot parse workout text. It only accepts descriptions that intervals.icu
parsed for real, and answers with the recorded workout_doc.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2

from running.adapters.intervals.calendar import IntervalsCalendar, RateLimiter

KEY = "test-key-not-real"

RECORDED: list[dict[str, Any]] = json.loads(
    (Path(__file__).parents[1] / "fixtures/intervals/events_list.json").read_text()
)


class FakeIntervals:
    def __init__(self) -> None:
        # The calendar starts with an event the app did not create.
        self.events = [dict(e) for e in RECORDED if e["external_id"] is None]
        self.parsed = {
            e["description"]: e["workout_doc"] for e in RECORDED if e["external_id"]
        }
        self.requests: list[httpx2.Request] = []
        self._next_id = 2000
        self.transport = httpx2.MockTransport(self._handle)

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        route = (request.method, request.url.path.removeprefix("/api/v1/athlete/0"))
        if route == ("POST", "/events/bulk"):
            return httpx2.Response(200, json=[self._upsert(e) for e in _body(request)])
        if route == ("PUT", "/events/bulk-delete"):
            doomed = {e["external_id"] for e in _body(request)}
            before = len(self.events)
            self.events = [e for e in self.events if e["external_id"] not in doomed]
            return httpx2.Response(
                200, json={"eventsDeleted": before - len(self.events)}
            )
        if route == ("GET", "/events"):
            return httpx2.Response(200, json=self.events)
        return httpx2.Response(404)

    def _upsert(self, sent: dict[str, Any]) -> dict[str, Any]:
        assert sent["description"] in self.parsed, "description never parsed for real"
        doc = self.parsed[sent["description"]]
        for event in self.events:
            if event["external_id"] == sent["external_id"]:
                event.update(sent, workout_doc=doc)
                return event
        self._next_id += 1
        event = {**sent, "id": self._next_id, "workout_doc": doc}
        self.events.append(event)
        return event


def _body(request: httpx2.Request) -> list[dict[str, Any]]:
    return json.loads(request.content)


class FakeTime:
    """A monotonic clock that only moves when someone sleeps."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def make_calendar(
    transport: httpx2.BaseTransport, sleep: Callable[[float], None] = lambda _: None
) -> IntervalsCalendar:
    time = FakeTime()
    return IntervalsCalendar(
        KEY,
        transport=transport,
        limiter=RateLimiter(monotonic=time.monotonic, sleep=time.sleep),
        sleep=sleep,
    )
