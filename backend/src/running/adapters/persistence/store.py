"""The app database behind the Store port: one connection, one transaction (AR21)."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Connection, Engine, delete, insert, select, update
from sqlalchemy.dialects.postgresql import insert as upsert

from running.adapters.persistence import tables as t
from running.application.ports.store import SyncStatus
from running.domain.history import Batch, BatchStatus, HistoryImport
from running.domain.pace_threshold import Origin, ThresholdStatus, ThresholdVersion
from running.domain.parameters import Parameters
from running.domain.runner_profile import RunnerProfile, Unavailability


class SqlStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    @contextmanager
    def transaction(self) -> Iterator["SqlTx"]:
        with self._engine.begin() as connection:
            yield SqlTx(connection)


class SqlTx:
    def __init__(self, connection: Connection) -> None:
        self._c = connection

    # parameter_set
    def current_parameters(self, athlete_id: UUID) -> tuple[UUID, Parameters] | None:
        row = self._c.execute(
            select(t.parameter_set.c.id, t.parameter_set.c["values"])
            .where(t.parameter_set.c.athlete_id == athlete_id)
            .order_by(t.parameter_set.c.version.desc())
            .limit(1)
        ).one_or_none()
        return (row.id, Parameters.from_json(row.values)) if row else None

    def add_parameters(
        self, athlete_id: UUID, version: int, parameters: Parameters, at: datetime
    ) -> UUID:
        new_id = uuid.uuid7()
        self._c.execute(
            insert(t.parameter_set).values(
                id=new_id,
                athlete_id=athlete_id,
                version=version,
                values=parameters.to_json(),
                created_at=at,
            )
        )
        return new_id

    # history_import
    def history(
        self, athlete_id: UUID, *, for_update: bool = False
    ) -> HistoryImport | None:
        query = select(t.history_import).where(
            t.history_import.c.athlete_id == athlete_id
        )
        if for_update:
            query = query.with_for_update()
        row = self._c.execute(query).one_or_none()
        if row is None:
            return None
        batches = self._c.execute(
            select(t.history_batch)
            .where(t.history_batch.c.import_id == row.id)
            .order_by(t.history_batch.c.seq)
        ).all()
        return HistoryImport(
            row.id,
            row.started_at,
            row.first_activity_on,
            row.parameter_set_id,
            tuple(
                Batch(b.seq, b.oldest, b.newest, BatchStatus(b.status), b.error_code)
                for b in batches
            ),
        )

    def create_history(
        self,
        athlete_id: UUID,
        started_at: datetime,
        first_activity_on: date | None,
        parameter_set_id: UUID,
        batches: list[Batch],
    ) -> UUID:
        import_id = uuid.uuid7()
        self._c.execute(
            insert(t.history_import).values(
                id=import_id,
                athlete_id=athlete_id,
                started_at=started_at,
                first_activity_on=first_activity_on,
                parameter_set_id=parameter_set_id,
            )
        )
        if batches:
            self._c.execute(
                insert(t.history_batch),
                [
                    {
                        "import_id": import_id,
                        "seq": b.seq,
                        "oldest": b.oldest,
                        "newest": b.newest,
                        "status": b.status.value,
                        "error_code": None,
                        "updated_at": started_at,
                    }
                    for b in batches
                ],
            )
        return import_id

    def set_batch(
        self,
        import_id: UUID,
        seq: int,
        status: BatchStatus,
        error_code: str | None,
        at: datetime,
    ) -> None:
        self._c.execute(
            update(t.history_batch)
            .where(
                t.history_batch.c.import_id == import_id, t.history_batch.c.seq == seq
            )
            .values(status=status.value, error_code=error_code, updated_at=at)
        )

    # pace_threshold
    def thresholds(self, athlete_id: UUID) -> list[ThresholdVersion]:
        rows = self._c.execute(
            select(t.pace_threshold)
            .where(t.pace_threshold.c.athlete_id == athlete_id)
            .order_by(t.pace_threshold.c.created_at)
        ).all()
        return [
            ThresholdVersion(
                r.id,
                r.s_per_km,
                Origin(r.origin),
                ThresholdStatus(r.status),
                r.reason,
                r.estimated_on,
                r.effective_from,
                r.confirmed_at,
            )
            for r in rows
        ]

    def add_threshold(
        self,
        athlete_id: UUID,
        version: ThresholdVersion,
        parameter_set_id: UUID,
        at: datetime,
    ) -> None:
        self._c.execute(
            insert(t.pace_threshold).values(
                id=version.id,
                athlete_id=athlete_id,
                s_per_km=version.s_per_km,
                origin=version.origin.value,
                status=version.status.value,
                reason=version.reason,
                estimated_on=version.estimated_on,
                effective_from=version.effective_from,
                confirmed_at=version.confirmed_at,
                parameter_set_id=parameter_set_id,
                created_at=at,
            )
        )

    def set_threshold_status(
        self,
        threshold_id: UUID,
        status: ThresholdStatus,
        effective_from: date | None = None,
        confirmed_at: datetime | None = None,
    ) -> None:
        self._c.execute(
            update(t.pace_threshold)
            .where(t.pace_threshold.c.id == threshold_id)
            .values(
                status=status.value,
                effective_from=effective_from,
                confirmed_at=confirmed_at,
            )
        )

    # runner_profile
    def profile(self, athlete_id: UUID) -> RunnerProfile | None:
        row = self._c.execute(
            select(t.runner_profile).where(t.runner_profile.c.athlete_id == athlete_id)
        ).one_or_none()
        if row is None:
            return None
        periods = self._c.execute(
            select(t.unavailability)
            .where(t.unavailability.c.athlete_id == athlete_id)
            .order_by(t.unavailability.c.start_on)
        ).all()
        return RunnerProfile(
            injuries_current=row.injuries_current,
            injuries_past=row.injuries_past,
            available_days=frozenset(row.available_days),
            long_run_day=row.long_run_day,
            unavailabilities=tuple(
                Unavailability(p.start_on, p.end_on, p.note) for p in periods
            ),
            timezone=row.timezone,
            nutrition=row.nutrition,
            validated_at=row.validated_at,
        )

    def save_profile(
        self, athlete_id: UUID, profile: RunnerProfile, at: datetime
    ) -> None:
        values = {
            "injuries_current": profile.injuries_current,
            "injuries_past": profile.injuries_past,
            "available_days": sorted(profile.available_days),
            "long_run_day": profile.long_run_day,
            "timezone": profile.timezone,
            "nutrition": profile.nutrition,
            "validated_at": profile.validated_at,
            "updated_at": at,
        }
        self._c.execute(
            upsert(t.runner_profile)
            .values(athlete_id=athlete_id, **values)
            .on_conflict_do_update(index_elements=["athlete_id"], set_=values)
        )
        self._c.execute(
            delete(t.unavailability).where(t.unavailability.c.athlete_id == athlete_id)
        )
        if profile.unavailabilities:
            self._c.execute(
                insert(t.unavailability),
                [
                    {
                        "id": uuid.uuid7(),
                        "athlete_id": athlete_id,
                        "start_on": p.start_on,
                        "end_on": p.end_on,
                        "note": p.note,
                    }
                    for p in profile.unavailabilities
                ],
            )

    # sync_status
    def sync_status(self, athlete_id: UUID) -> SyncStatus | None:
        row = self._c.execute(
            select(t.sync_status).where(t.sync_status.c.athlete_id == athlete_id)
        ).one_or_none()
        if row is None:
            return None
        return SyncStatus(row.reception_ok, row.reception_code, row.last_sync_at)

    def save_sync_status(
        self, athlete_id: UUID, status: SyncStatus, at: datetime
    ) -> None:
        values = {
            "reception_ok": status.reception_ok,
            "reception_code": status.reception_code,
            "last_sync_at": status.last_sync_at,
            "updated_at": at,
        }
        self._c.execute(
            upsert(t.sync_status)
            .values(athlete_id=athlete_id, **values)
            .on_conflict_do_update(index_elements=["athlete_id"], set_=values)
        )

    # job_progress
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
    ) -> None:
        values = {
            "steps_done": steps_done,
            "steps_total": steps_total,
            "step": step,
            "error_code": error_code,
            "updated_at": at,
        }
        self._c.execute(
            upsert(t.job_progress)
            .values(job_id=job_id, athlete_id=athlete_id, kind=kind, **values)
            .on_conflict_do_update(index_elements=["job_id"], set_=values)
        )
