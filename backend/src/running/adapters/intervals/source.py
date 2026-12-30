"""intervals.icu as the source of facts: GET only, so nothing is written (AR47)."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any

from running.adapters.intervals.activities import RUN_TYPES
from running.adapters.intervals.client import IntervalsClient, IntervalsUnavailable
from running.application.ports.source import Raw, SourceFailure

# Kept streams (AD-2); GAP is computed by intervals.icu as `ga_velocity` (OQ-4).
STREAM_TYPES = (
    "time",
    "distance",
    "heartrate",
    "altitude",
    "fixed_altitude",
    "ga_velocity",
)
FAR_PAST, FAR_FUTURE = "1970-01-01", "2100-01-01"


@contextmanager
def _failures() -> Iterator[None]:
    try:
        yield
    except IntervalsUnavailable as error:
        if error.status in (401, 403):
            raise SourceFailure(SourceFailure.KEY_REFUSED, str(error)) from error
        if error.status == 429:
            raise SourceFailure(SourceFailure.QUOTA, str(error)) from error
        raise SourceFailure(SourceFailure.UNAVAILABLE, str(error)) from error


class IntervalsSource:
    def __init__(self, client: IntervalsClient) -> None:
        self._client = client

    def _get(self, path: str, **params: str) -> Any:
        with _failures():
            return self._client.request("GET", path, params=params).json()

    def first_activity_day(self) -> date | None:
        # The listing is newest first, with no "oldest only" option: read it once.
        listed = self._get(
            self._client.athlete("/activities"), oldest=FAR_PAST, newest=FAR_FUTURE
        )
        # The history starts with the first run: other sports are never read.
        days = [
            str(a.get("start_date_local", ""))[:10]
            for a in listed
            if a.get("type") in RUN_TYPES
        ]
        return min((date.fromisoformat(d) for d in days if d), default=None)

    def activities(self, oldest: date, newest: date) -> list[Raw]:
        return self._get(
            self._client.athlete("/activities"),
            oldest=oldest.isoformat(),
            newest=newest.isoformat(),
        )

    def streams(self, activity_id: str) -> Raw:
        path = f"/activity/{activity_id}/streams.json"
        try:
            listed = self._client.request(
                "GET", path, params={"types": ",".join(STREAM_TYPES)}
            ).json()
        except IntervalsUnavailable as error:
            if error.status == 404:  # a manual entry has no streams
                return {}
            with _failures():
                raise
        return {s["type"]: s["data"] for s in listed if s.get("data")}

    def laps(self, activity_id: str) -> list[Raw]:
        try:
            raw = self._client.request(
                "GET", f"/activity/{activity_id}", params={"intervals": "true"}
            ).json()
        except IntervalsUnavailable as error:
            if error.status == 404:
                return []
            with _failures():
                raise
        return list(raw.get("icu_intervals") or [])

    def wellness(self, oldest: date, newest: date) -> list[Raw]:
        return self._get(
            self._client.athlete("/wellness"),
            oldest=oldest.isoformat(),
            newest=newest.isoformat(),
        )

    def run_settings(self) -> Raw:
        return self._get(self._client.athlete("/sport-settings/Run"))
