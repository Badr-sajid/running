"""The app database, one transaction per use case (AR21)."""

from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from running.domain.history import Batch, BatchStatus, HistoryImport
from running.domain.pace_threshold import ThresholdStatus, ThresholdVersion
from running.domain.parameters import Parameters
from running.domain.runner_profile import RunnerProfile


@dataclass(frozen=True)
class SyncStatus:
    reception_ok: bool
    reception_code: str | None
    last_sync_at: datetime | None


class Tx(Protocol):
    # parameter_set (AD-11)
    def current_parameters(
        self, athlete_id: UUID
    ) -> tuple[UUID, Parameters] | None: ...

    def add_parameters(
        self, athlete_id: UUID, version: int, parameters: Parameters, at: datetime
    ) -> UUID: ...

    # history_import (AD-2)
    def history(
        self, athlete_id: UUID, *, for_update: bool = False
    ) -> HistoryImport | None: ...

    def create_history(
        self,
        athlete_id: UUID,
        started_at: datetime,
        first_activity_on: date | None,
        parameter_set_id: UUID,
        batches: list[Batch],
    ) -> UUID: ...

    def set_batch(
        self,
        import_id: UUID,
        seq: int,
        status: BatchStatus,
        error_code: str | None,
        at: datetime,
    ) -> None: ...

    # pace_threshold (AD-27)
    def thresholds(self, athlete_id: UUID) -> list[ThresholdVersion]: ...

    def add_threshold(
        self,
        athlete_id: UUID,
        version: ThresholdVersion,
        parameter_set_id: UUID,
        at: datetime,
    ) -> None: ...

    def set_threshold_status(
        self,
        threshold_id: UUID,
        status: ThresholdStatus,
        effective_from: date | None = None,
        confirmed_at: datetime | None = None,
    ) -> None: ...

    # runner_profile (FR-2)
    def profile(self, athlete_id: UUID) -> RunnerProfile | None: ...

    def save_profile(
        self, athlete_id: UUID, profile: RunnerProfile, at: datetime
    ) -> None: ...

    # sync_status, reception part (AD-18)
    def sync_status(self, athlete_id: UUID) -> SyncStatus | None: ...

    def save_sync_status(
        self, athlete_id: UUID, status: SyncStatus, at: datetime
    ) -> None: ...

    # job_progress (AD-6)
    def save_progress(
        self,
        job_id: int,
        athlete_id: UUID,
        kind: str,
        steps_done: int,
        steps_total: int,
        step: str | None,
        error_code: str | None,
        at: datetime,
    ) -> None: ...


class Store(Protocol):
    def transaction(self) -> AbstractContextManager[Tx]: ...
