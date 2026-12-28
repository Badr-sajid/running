"""Reading intervals.icu, raw. Reads only: the import never writes there (AR47)."""

from datetime import date
from typing import Any, Protocol

type Raw = dict[str, Any]


class SourceFailure(Exception):
    """A read failed. `code` is stable: shown to the athlete, kept on the batch."""

    KEY_REFUSED = "INTERVALS_KEY_REFUSED"
    QUOTA = "INTERVALS_QUOTA"
    UNAVAILABLE = "INTERVALS_UNAVAILABLE"

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


class Source(Protocol):
    def first_activity_day(self) -> date | None:
        """Day of the oldest activity of the account, None if it has none."""
        ...

    def activities(self, oldest: date, newest: date) -> list[Raw]:
        """Every activity from `oldest` to `newest`, both included, as returned."""
        ...

    def streams(self, activity_id: str) -> Raw:
        """The streams of a run, by type: time, distance, heartrate, altitude, GAP."""
        ...

    def laps(self, activity_id: str) -> list[Raw]:
        """The laps of a run (intervals.icu intervals), indexes into its streams."""
        ...

    def wellness(self, oldest: date, newest: date) -> list[Raw]: ...

    def run_settings(self) -> Raw:
        """The run settings, of which only HR zones, LTHR and gap_model are kept."""
        ...
