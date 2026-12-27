"""Read-only access to the runs intervals.icu holds: summary, laps and streams."""

from dataclasses import dataclass
from datetime import date
from typing import Any

from running.adapters.intervals.client import IntervalsClient
from running.adapters.intervals.workout_format import (
    UnreadableWorkout,
    from_workout_doc,
)
from running.domain.laps import Lap
from running.domain.workout import Block

RUN_TYPES = frozenset({"Run", "TrailRun", "VirtualRun"})


@dataclass(frozen=True)
class RunActivity:
    id: str
    day: date
    name: str
    distance_m: float
    moving_time_s: int
    average_hr: int | None
    gap_s_per_km: int | None
    gap_model: str | None
    average_temp: float | None
    weather_temp: float | None
    training_load: int | None
    load_source: str | None
    stream_types: tuple[str, ...]
    paired_event_id: int | None


class IntervalsActivities:
    def __init__(self, client: IntervalsClient) -> None:
        self._client = client

    def runs(self, oldest: date, newest: date) -> list[RunActivity]:
        """Runs from `oldest` to `newest`, both included, oldest first."""
        raw: list[dict[str, Any]] = self._get(
            self._client.athlete("/activities"),
            params={"oldest": oldest.isoformat(), "newest": newest.isoformat()},
        )
        runs = [_run(a) for a in raw if a.get("type") in RUN_TYPES]
        return sorted(runs, key=lambda run: (run.day, run.id))

    def laps(self, activity_id: str) -> list[Lap]:
        raw = self._get(f"/activity/{activity_id}", params={"intervals": "true"})
        return [_lap(i) for i in raw.get("icu_intervals") or ()]

    def streams(self, activity_id: str, types: tuple[str, ...]) -> dict[str, list[Any]]:
        """Each stream asked for that the activity has; missing ones are left out."""
        raw = self._get(
            f"/activity/{activity_id}/streams.json", params={"types": ",".join(types)}
        )
        return {s["type"]: s["data"] for s in raw if s.get("data")}

    def planned_blocks(self, event_id: int) -> tuple[Block, ...] | None:
        """The Blocs of a planned workout, or None when its text is not ours."""
        event = self._get(self._client.athlete(f"/events/{event_id}"))
        try:
            return from_workout_doc(event.get("workout_doc") or {})
        except UnreadableWorkout:
            return None

    def _get(self, path: str, **kwargs: Any) -> Any:
        return self._client.request("GET", path, **kwargs).json()


def _speed_to_pace(speed: float | None) -> int | None:
    return round(1000 / speed) if speed else None


def _run(raw: dict[str, Any]) -> RunActivity:
    return RunActivity(
        id=raw["id"],
        day=date.fromisoformat(raw["start_date_local"][:10]),
        name=raw.get("name") or "",
        distance_m=raw.get("distance") or 0.0,
        moving_time_s=raw.get("moving_time") or 0,
        average_hr=raw.get("average_heartrate"),
        gap_s_per_km=_speed_to_pace(raw.get("gap")),
        gap_model=raw.get("gap_model"),
        average_temp=raw.get("average_temp"),
        weather_temp=raw.get("average_weather_temp"),
        training_load=raw.get("icu_training_load"),
        load_source=_load_source(raw),
        stream_types=tuple(raw.get("stream_types") or ()),
        paired_event_id=raw.get("paired_event_id"),
    )


def _load_source(raw: dict[str, Any]) -> str | None:
    """Which of power, pace or heart rate gave the training load intervals.icu kept."""
    load = raw.get("icu_training_load")
    if load is None:
        return None
    for field, kind in (
        ("power_load", None),
        ("pace_load", "pace_load_type"),
        ("hr_load", "hr_load_type"),
    ):
        if raw.get(field) == load:
            name = field.removesuffix("_load")
            return f"{name} ({raw[kind]})" if kind and raw.get(kind) else name
    return "other"


def _lap(raw: dict[str, Any]) -> Lap:
    return Lap(
        moving_time_s=raw.get("moving_time") or 0,
        distance_m=raw.get("distance") or 0.0,
        average_hr=raw.get("average_heartrate"),
        gap_s_per_km=_speed_to_pace(raw.get("gap")),
    )
