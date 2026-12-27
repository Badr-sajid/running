from datetime import datetime
from typing import Protocol
from uuid import UUID

from running.domain.athlete import Athlete


class Athletes(Protocol):
    def get(self, athlete_id: UUID) -> Athlete: ...

    def set_first_name(self, athlete_id: UUID, first_name: str, at: datetime) -> None:
        """Store the first name, in a transaction of its own."""
        ...
