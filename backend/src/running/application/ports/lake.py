"""Writing the lake: ingestion appends bronze, dbt builds silver and gold (AD-2)."""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from running.application.ports.source import Raw


class Bronze(Protocol):
    def append(
        self,
        fetched_at: datetime,
        *,
        activities: Sequence[Raw] = (),
        streams: Sequence[Raw] = (),
        wellness: Sequence[Raw] = (),
        sport_settings: Sequence[Raw] = (),
        absent_activity_ids: Sequence[str] = (),
    ) -> None:
        """Append everything in one transaction, so one DuckLake snapshot."""
        ...


class Transformer(Protocol):
    def build(self, sources: Sequence[str]) -> None:
        """dbt build of the models downstream of these bronze tables (AD-6)."""
        ...
