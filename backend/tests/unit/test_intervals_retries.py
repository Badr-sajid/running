"""Retries and rate limiting of the intervals.icu adapter (AD-15, NFR7)."""

import httpx2
import pytest
from support.calendar_contract import TEST_WORKOUT
from support.fake_intervals import KEY, FakeTime, make_calendar

from running.adapters.intervals.calendar import IntervalsCalendar, RateLimiter
from running.application.ports.calendar import CalendarRefused, CalendarUnavailable


def scripted(*answers: int | Exception, retry_after: str | None = None):
    """A transport that gives the answers in order: a status code or an exception."""
    calls: list[httpx2.Request] = []
    queue = list(answers)

    def handle(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        headers = {"Retry-After": retry_after} if retry_after and answer == 429 else {}
        return httpx2.Response(answer, json=[], headers=headers)

    return httpx2.MockTransport(handle), calls


def test_server_errors_are_retried_with_growing_waits() -> None:
    transport, calls = scripted(503, 502, 500, 200)
    sleeps: list[float] = []

    assert make_calendar(transport, sleeps.append).get(TEST_WORKOUT.id) is None

    assert len(calls) == 4
    assert sleeps == [0.5, 1.0, 2.0]


def test_429_waits_at_least_retry_after() -> None:
    transport, calls = scripted(429, 200, retry_after="3")
    sleeps: list[float] = []

    make_calendar(transport, sleeps.append).get(TEST_WORKOUT.id)

    assert sleeps == [3.0]


def test_network_errors_are_retried() -> None:
    transport, calls = scripted(httpx2.ConnectError("down"), 200)

    make_calendar(transport).get(TEST_WORKOUT.id)

    assert len(calls) == 2


def test_gives_up_after_five_attempts() -> None:
    transport, calls = scripted(503, 503, 503, 503, 503)
    sleeps: list[float] = []

    with pytest.raises(CalendarUnavailable):
        make_calendar(transport, sleeps.append).get(TEST_WORKOUT.id)

    assert len(calls) == 5
    assert sleeps == [0.5, 1.0, 2.0, 4.0]


def test_gives_up_at_once_when_retry_after_is_too_long() -> None:
    transport, calls = scripted(429, retry_after="370")
    sleeps: list[float] = []

    with pytest.raises(CalendarUnavailable):
        make_calendar(transport, sleeps.append).get(TEST_WORKOUT.id)

    assert len(calls) == 1
    assert sleeps == []


def test_client_errors_are_not_retried_and_hide_the_key() -> None:
    transport, calls = scripted(401)

    with pytest.raises(CalendarUnavailable) as error:
        make_calendar(transport).get(TEST_WORKOUT.id)

    assert len(calls) == 1
    assert KEY not in str(error.value)


def test_limiter_spaces_requests_at_8_per_second() -> None:
    time = FakeTime()
    limiter = RateLimiter(monotonic=time.monotonic, sleep=time.sleep)

    for _ in range(9):
        limiter.wait()

    assert time.sleeps == [0.125] * 8
    assert time.now == 1.0


def test_limiter_does_not_wait_after_a_pause() -> None:
    time = FakeTime()
    limiter = RateLimiter(monotonic=time.monotonic, sleep=time.sleep)
    limiter.wait()

    time.now += 5.0
    limiter.wait()

    assert time.sleeps == []


def test_every_attempt_goes_through_the_limiter() -> None:
    time = FakeTime()
    transport, calls = scripted(503, 503, 200)
    calendar = IntervalsCalendar(
        KEY,
        transport=transport,
        limiter=RateLimiter(monotonic=time.monotonic, sleep=time.sleep),
        sleep=lambda _: None,
    )

    calendar.get(TEST_WORKOUT.id)

    # Retry waits do not move this clock, so each new attempt waits its turn.
    assert len(calls) == 3
    assert time.sleeps == [0.125, 0.125]


def test_a_refused_workout_is_told_apart_from_an_outage() -> None:
    for answer in (400, 422):
        transport, calls = scripted(answer)
        with pytest.raises(CalendarRefused) as refused:
            make_calendar(transport).upsert(TEST_WORKOUT)
        assert refused.value.code == "INTERVALS_REFUSED" and len(calls) == 1
    transport, _ = scripted(401)
    with pytest.raises(CalendarUnavailable) as key:
        make_calendar(transport).upsert(TEST_WORKOUT)
    assert not isinstance(key.value, CalendarRefused)
