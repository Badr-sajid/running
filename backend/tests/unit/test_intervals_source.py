"""The intervals.icu source reads running only (Badr's decision, 2026-12-30)."""

from datetime import date

import httpx2
from support.fake_intervals import KEY, FakeTime

from running.adapters.intervals.client import IntervalsClient, RateLimiter
from running.adapters.intervals.source import IntervalsSource


def source_listing(activities: list[dict]) -> IntervalsSource:
    def handle(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=activities)

    time = FakeTime()
    client = IntervalsClient(
        KEY,
        transport=httpx2.MockTransport(handle),
        limiter=RateLimiter(monotonic=time.monotonic, sleep=time.sleep),
        sleep=lambda _: None,
    )
    return IntervalsSource(client)


def test_the_history_starts_with_the_first_run_not_another_sport() -> None:
    source = source_listing(
        [
            {"id": "i2", "type": "Run", "start_date_local": "2026-12-20T07:30:00"},
            {"id": "i1", "type": "Ride", "start_date_local": "2026-11-02T07:30:00"},
        ]
    )

    assert source.first_activity_day() == date(2026, 12, 20)


def test_an_account_with_no_run_has_no_history_start() -> None:
    source = source_listing(
        [{"id": "i1", "type": "Swim", "start_date_local": "2026-11-02T07:30:00"}]
    )

    assert source.first_activity_day() is None
