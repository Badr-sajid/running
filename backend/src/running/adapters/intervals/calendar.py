"""The Calendar port on intervals.icu, with a personal API key (ADR 0003).

Both writes are idempotent (upsert and delete by external_id), so the client's
retries are safe.
"""

from datetime import date
from typing import Any
from uuid import UUID

import httpx2

from running.adapters.intervals.client import (
    IntervalsClient,
    IntervalsUnavailable,
    RateLimiter,
)
from running.adapters.intervals.workout_format import from_workout_doc, to_description
from running.application.ports.calendar import CalendarRefused, CalendarUnavailable
from running.domain.workout import Workout

__all__ = ["IntervalsCalendar", "RateLimiter"]

# intervals.icu has no lookup by external_id: get() lists every planned workout.
ALL_TIME = {"oldest": "1970-01-01", "newest": "2100-12-31"}
# The request itself is refused: the next workout may be accepted.
REFUSED = frozenset({400, 409, 413, 422})
ALL_WORKOUTS = {**ALL_TIME, "category": "WORKOUT"}


class IntervalsCalendar:
    def __init__(self, api_key: str, athlete_id: str = "0", **client: Any) -> None:
        """`client` goes to IntervalsClient: transport, limiter, sleep, retry limits."""
        self._client = IntervalsClient(api_key, athlete_id, **client)

    @classmethod
    def on(cls, client: IntervalsClient) -> IntervalsCalendar:
        """A calendar sharing an existing client, and so its rate limiter."""
        calendar = cls.__new__(cls)
        calendar._client = client
        return calendar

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

    def planned_fit(self, workout_id: UUID) -> bytes | None:
        """The FIT file intervals.icu builds for the workout: what a watch receives."""
        for event in self._request("GET", "/events", params=ALL_WORKOUTS).json():
            if event.get("external_id") == str(workout_id):
                return self._request(
                    "GET", f"/events/{event['id']}/download.fit"
                ).content
        return None

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx2.Response:
        try:
            return self._client.request(method, self._client.athlete(path), **kwargs)
        except IntervalsUnavailable as error:
            code = "INTERVALS_UNAVAILABLE"
            if error.status in (401, 403):
                code = "INTERVALS_KEY_REFUSED"
            elif error.status == 429:
                code = "INTERVALS_QUOTA"
            elif error.status in REFUSED:
                raise CalendarRefused(str(error)) from error
            raise CalendarUnavailable(str(error), code) from error


def _event(workout: Workout) -> dict[str, str]:
    return {
        "category": "WORKOUT",
        "type": "Run",
        "external_id": str(workout.id),
        "start_date_local": f"{workout.day.isoformat()}T00:00:00",
        "name": workout.name,
        "description": to_description(workout.blocks),
    }
