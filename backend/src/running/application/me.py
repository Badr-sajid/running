"""Use cases of the athlete using the app: read and give a first name (FR2)."""

from uuid import UUID

from running.application.ports.athletes import Athletes
from running.application.ports.clock import Clock
from running.domain.athlete import Athlete, clean_first_name


def read_me(athletes: Athletes, athlete_id: UUID) -> Athlete:
    return athletes.get(athlete_id)


def give_first_name(
    athletes: Athletes, clock: Clock, athlete_id: UUID, raw: str
) -> Athlete:
    """Store the first name; raises InvalidFirstName before writing anything."""
    athletes.set_first_name(athlete_id, clean_first_name(raw), clock.now())
    return athletes.get(athlete_id)
