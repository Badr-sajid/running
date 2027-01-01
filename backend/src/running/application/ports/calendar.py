"""The training calendar the watch reads from: intervals.icu in v1 (AD-5, ADR 0003)."""

from typing import Protocol
from uuid import UUID

from running.domain.workout import Workout


class CalendarUnavailable(Exception):
    """The calendar could not be reached, or kept failing after the retries.

    `code` is stable, shown in Synchro: the same codes as the source's failures.
    """

    def __init__(self, message: str, code: str = "INTERVALS_UNAVAILABLE") -> None:
        super().__init__(message)
        self.code = code


class CalendarRefused(CalendarUnavailable):
    """The calendar answered and refuses this one workout: the others may pass."""

    def __init__(self, message: str, code: str = "INTERVALS_REFUSED") -> None:
        super().__init__(message, code)


class Calendar(Protocol):
    """Each method raises CalendarUnavailable when the calendar cannot answer."""

    def upsert(self, workout: Workout) -> None:
        """Publish the workout, or update it in place if it is already published.

        The workout id identifies it in the calendar: publishing it again, editing it
        or moving it to another day never creates a second event.
        """
        ...

    def delete(self, workout_id: UUID) -> None:
        """Remove the workout, if present. Never touches other events."""
        ...

    def get(self, workout_id: UUID) -> Workout | None:
        """Read the workout back as the calendar understood it, or None if absent."""
        ...
