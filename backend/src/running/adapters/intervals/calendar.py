"""The Calendar port on intervals.icu, with a personal API key (ADR 0003).

Every call goes through one rate limiter and one retry loop (AD-15): at most about
8 requests per second, and a growing wait after a 429, a 5xx or a network error.
Both writes are idempotent (upsert and delete by external_id), so retrying is safe.
"""

import time
from collections.abc import Callable
from datetime import date
from typing import Any
from uuid import UUID

import httpx2

from running.adapters.intervals.workout_format import from_workout_doc, to_description
from running.application.ports.calendar import CalendarUnavailable
from running.domain.workout import Workout

BASE_URL = "https://intervals.icu/api/v1"

# intervals.icu has no lookup by external_id: get() lists every planned workout.
ALL_TIME = {"oldest": "1970-01-01", "newest": "2100-12-31"}
ALL_WORKOUTS = {**ALL_TIME, "category": "WORKOUT"}


class RateLimiter:
    """Spaces requests at least `interval_s` apart: 0.125 s is 8 requests per second."""

    def __init__(
        self,
        interval_s: float = 0.125,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._interval_s = interval_s
        self._monotonic = monotonic
        self._sleep = sleep
        self._next_at = 0.0

    def wait(self) -> None:
        now = self._monotonic()
        if now < self._next_at:
            self._sleep(self._next_at - now)
            now = self._next_at
        self._next_at = now + self._interval_s


class IntervalsCalendar:
    def __init__(
        self,
        api_key: str,
        athlete_id: str = "0",
        *,
        transport: httpx2.BaseTransport | None = None,
        limiter: RateLimiter | None = None,
        sleep: Callable[[float], None] = time.sleep,
        max_attempts: int = 5,
        first_wait_s: float = 0.5,
        max_wait_s: float = 60.0,
    ) -> None:
        self._client = httpx2.Client(
            base_url=f"{BASE_URL}/athlete/{athlete_id}",
            auth=httpx2.BasicAuth("API_KEY", api_key),
            headers={"User-Agent": "running/0.1"},
            timeout=10.0,
            transport=transport,
        )
        self._limiter = limiter or RateLimiter()
        self._sleep = sleep
        self._max_attempts = max_attempts
        self._first_wait_s = first_wait_s
        self._max_wait_s = max_wait_s

    def __enter__(self) -> IntervalsCalendar:
        return self

    def __exit__(self, *_: object) -> None:
        self._client.close()

    def upsert(self, workout: Workout) -> None:
        self._request(
            "POST", "/events/bulk", params={"upsert": "true"}, json=[_event(workout)]
        )

    def delete(self, workout_id: UUID) -> None:
        self._request(
            "PUT", "/events/bulk-delete", json=[{"external_id": str(workout_id)}]
        )

    def get(self, workout_id: UUID) -> Workout | None:
        events = self._request("GET", "/events", params=ALL_WORKOUTS).json()
        matches = [e for e in events if e.get("external_id") == str(workout_id)]
        if not matches:
            return None
        if len(matches) > 1:
            raise CalendarUnavailable(f"{len(matches)} events share one external_id")
        (event,) = matches
        try:
            return Workout(
                id=workout_id,
                day=date.fromisoformat(event["start_date_local"][:10]),
                name=event["name"],
                blocks=from_workout_doc(event["workout_doc"]),
            )
        except (KeyError, TypeError, ValueError) as error:
            # A missing or unexpected field (UnreadableWorkout is a ValueError): the
            # calendar did not answer with a workout this app can read.
            raise CalendarUnavailable(
                f"event {workout_id} cannot be read back: {error!r}"
            ) from error

    def all_events(self) -> list[dict[str, Any]]:
        """Every calendar event, of any category, as intervals.icu returns it.

        Not part of the Calendar port: the trial tool uses it to prove that the other
        events were left alone.
        """
        return self._request("GET", "/events", params=ALL_TIME).json()

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx2.Response:
        for attempt in range(1, self._max_attempts + 1):
            self._limiter.wait()
            response: httpx2.Response | None = None
            try:
                response = self._client.request(method, path, **kwargs)
            except httpx2.TransportError:
                pass  # network trouble: retried like a 5xx
            else:
                if not _retryable(response.status_code):
                    if response.is_error:
                        raise CalendarUnavailable(
                            f"intervals.icu answered {response.status_code}"
                            f" to {method} {path}"
                        )
                    return response
            if attempt == self._max_attempts:
                break
            wait_s = self._first_wait_s * 2 ** (attempt - 1)
            retry_after = _retry_after_s(response)
            if retry_after is not None:
                wait_s = max(wait_s, retry_after)
            if wait_s > self._max_wait_s:
                break
            self._sleep(wait_s)
        raise CalendarUnavailable(f"intervals.icu kept failing on {method} {path}")


def _event(workout: Workout) -> dict[str, str]:
    return {
        "category": "WORKOUT",
        "type": "Run",
        "external_id": str(workout.id),
        "start_date_local": f"{workout.day.isoformat()}T00:00:00",
        "name": workout.name,
        "description": to_description(workout.blocks),
    }


def _retryable(status: int) -> bool:
    return status == 429 or status >= 500


def _retry_after_s(response: httpx2.Response | None) -> float | None:
    """Seconds from a Retry-After header; an HTTP date is ignored."""
    if response is None:
        return None
    value = response.headers.get("retry-after", "")
    return float(value) if value.isdigit() else None
