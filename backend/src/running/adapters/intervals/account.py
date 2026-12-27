"""Read-only facts about the intervals.icu account: who it is, and its run settings."""

from dataclasses import dataclass
from typing import Any

from running.adapters.intervals.client import IntervalsClient


@dataclass(frozen=True)
class RunSettings:
    """What intervals.icu holds for runs. The app never writes any of it (AD-27)."""

    hr_zones: tuple[int, ...]
    threshold_pace_s_per_km: int | None
    gap_model: str | None


class IntervalsAccount:
    def __init__(self, client: IntervalsClient) -> None:
        self._client = client

    def athlete_id(self) -> str:
        """The account's own id, e.g. "i123456", whatever id the key was given."""
        return str(self._client.request("GET", self._client.athlete()).json()["id"])

    def run_settings(self) -> RunSettings:
        raw: dict[str, Any] = self._client.request(
            "GET", self._client.athlete("/sport-settings/Run")
        ).json()
        speed = raw.get("threshold_pace")  # metres per second
        return RunSettings(
            hr_zones=tuple(raw.get("hr_zones") or ()),
            threshold_pace_s_per_km=round(1000 / speed) if speed else None,
            gap_model=raw.get("gap_model"),
        )
