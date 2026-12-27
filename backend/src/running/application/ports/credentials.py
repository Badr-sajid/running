from typing import Protocol
from uuid import UUID


class Credentials(Protocol):
    """External keys, per athlete (AD-16). In v1 they come from the environment."""

    def intervals_api_key(self, athlete_id: UUID) -> str: ...
