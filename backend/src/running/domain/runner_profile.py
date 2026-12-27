"""What the import does not know: injuries, availability, long run day (FR-2, FR-3)."""

from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
INJURIES_MAX_LENGTH = 2000


class InvalidProfile(ValueError):
    """`code` is the stable API error code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Unavailability:
    start_on: date
    end_on: date
    note: str = ""


@dataclass(frozen=True)
class RunnerProfile:
    injuries_current: str
    injuries_past: str
    available_days: frozenset[str]
    long_run_day: str
    unavailabilities: tuple[Unavailability, ...]
    timezone: str
    # The nutrition slot exists, empty in v1 (FR-3).
    nutrition: dict[str, object] | None = None
    validated_at: datetime | None = field(default=None, compare=False)


def check(profile: RunnerProfile) -> RunnerProfile:
    unknown = profile.available_days - set(DAYS)
    if unknown or profile.long_run_day not in DAYS:
        raise InvalidProfile("UNKNOWN_DAY")
    if not profile.available_days:
        raise InvalidProfile("NO_AVAILABLE_DAY")
    if profile.long_run_day not in profile.available_days:
        raise InvalidProfile("LONG_RUN_DAY_UNAVAILABLE")
    for period in profile.unavailabilities:
        if period.end_on < period.start_on:
            raise InvalidProfile("UNAVAILABILITY_ENDS_BEFORE_START")
    if (
        max(len(profile.injuries_current), len(profile.injuries_past))
        > INJURIES_MAX_LENGTH
    ):
        raise InvalidProfile("INJURIES_TOO_LONG")
    try:
        ZoneInfo(profile.timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise InvalidProfile("UNKNOWN_TIMEZONE") from error
    return profile
