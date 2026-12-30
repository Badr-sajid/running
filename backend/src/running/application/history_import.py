"""The initial import of the history (FR-1, AD-2, AD-6)."""

import logging
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from running.application.calendar_day import today
from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.lake import Bronze, Transformer
from running.application.ports.source import Raw, Source, SourceFailure
from running.application.ports.store import Store
from running.application.threshold import bootstrap_threshold
from running.domain.history import (
    BatchStatus,
    HistoryImport,
    first_unfinished,
    history_ready,
    plan_batches,
)

log = logging.getLogger(__name__)

RUN_TYPES = frozenset({"Run", "TrailRun", "VirtualRun"})
SOURCES = (
    "intervals__activities",
    "intervals__streams",
    "intervals__wellness",
    "intervals__sport_settings",
)


@dataclass(frozen=True)
class HistoryView:
    status: Literal["not_started", "running", "failed", "done"]
    batches_done: int
    batches_total: int
    ready: bool
    error_code: str | None
    active_job_id: int | None


def _view(
    history: HistoryImport | None, day: date, months: int, active: int | None
) -> HistoryView:
    if history is None:
        return HistoryView("not_started", 0, 0, False, None, active)
    batches = list(history.batches)
    done = sum(b.status is BatchStatus.DONE for b in batches)
    failed = next((b for b in batches if b.status is BatchStatus.FAILED), None)
    if done == len(batches):
        status = "done"
    elif failed is not None and active is None:
        status = "failed"
    else:
        status = "running"
    return HistoryView(
        status,
        done,
        len(batches),
        history_ready(batches, day, months),
        failed.error_code if failed and status == "failed" else None,
        active,
    )


def import_status(
    store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID
) -> HistoryView:
    with store.transaction() as tx:
        history = tx.history(athlete_id)
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
    return _view(
        history, day, parameters.history_ready_months, jobs.active_batch(athlete_id)
    )


def start_import(
    store: Store, source: Source, jobs: Jobs, clock: Clock, athlete_id: UUID
) -> HistoryView:
    """Start the import, or resume it at the first batch not done ("Réessayer").

    Idempotent: a batch already queued or running is left alone.
    """
    with store.transaction() as tx:
        exists = tx.history(athlete_id) is not None
    if not exists:
        try:
            first_day = source.first_activity_day()
        except SourceFailure as failure:
            # Nothing is planned: the screen shows the cause and "Réessayer".
            log.warning("import not started: %s", failure.code)
            raise
        with store.transaction() as tx:
            if tx.history(athlete_id, for_update=True) is None:
                parameter_set_id, parameters = current_parameters(
                    tx, athlete_id, clock.now()
                )
                day = today(tx, clock, athlete_id)
                batches = (
                    plan_batches(first_day, day, parameters.import_batch_days)
                    if first_day
                    else []
                )
                tx.create_history(
                    athlete_id, clock.now(), first_day, parameter_set_id, batches
                )
    resume_import(store, jobs, clock, athlete_id)
    return import_status(store, jobs, clock, athlete_id)


def resume_import(store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID) -> None:
    """Queue the first batch not done, unless one is already queued or running."""
    if jobs.active_batch(athlete_id) is not None:
        return
    with store.transaction() as tx:
        history = tx.history(athlete_id, for_update=True)
        if history is None:
            return
        batch = first_unfinished(list(history.batches))
        if batch is None:
            return
        if batch.status is BatchStatus.FAILED:
            tx.set_batch(history.id, batch.seq, BatchStatus.PENDING, None, clock.now())
    jobs.enqueue_batch(athlete_id, batch.seq)


@dataclass(frozen=True)
class Reader:
    """What a batch needs to read and write; plugged in by the worker."""

    source: Source
    bronze: Bronze
    transformer: Transformer
    facts: DecisionFacts


def fetch_period(
    source: Source, oldest: date, newest: date, streams_since: date
) -> tuple[list[Raw], list[Raw], list[Raw]]:
    """The runs, their streams since `streams_since`, and wellness. Another sport
    never enters the lake: only running is read (Badr's decision, 2026-12-30)."""
    activities = [
        a for a in source.activities(oldest, newest) if a.get("type") in RUN_TYPES
    ]
    streams = []
    for activity in activities:
        day = date.fromisoformat(str(activity.get("start_date_local", ""))[:10])
        if day >= streams_since:
            run_id = str(activity["id"])
            # The laps travel with the streams they index into (silver_lap).
            streams.append(
                {
                    "icu_activity_id": run_id,
                    **source.streams(run_id),
                    "laps": source.laps(run_id),
                }
            )
    return activities, streams, source.wellness(oldest, newest)


def run_batch(
    store: Store, reader: Reader, jobs: Jobs, clock: Clock, athlete_id: UUID, seq: int
) -> None:
    """Ingest one batch, then dbt build; a batch is done when its build succeeded."""
    with store.transaction() as tx:
        history = tx.history(athlete_id, for_update=True)
        if history is None:
            return
        batch = next((b for b in history.batches if b.seq == seq), None)
        if batch is None or batch.status is BatchStatus.DONE:
            return
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
        was_ready = history_ready(
            list(history.batches), day, parameters.history_ready_months
        )
        tx.set_batch(history.id, seq, BatchStatus.RUNNING, None, clock.now())
    try:
        streams_since = day - timedelta(days=parameters.stream_depth_days)
        activities, streams, wellness = fetch_period(
            reader.source, batch.oldest, batch.newest, streams_since
        )
        settings = [reader.source.run_settings()] if seq == 0 else []
        reader.bronze.append(
            clock.now(),
            activities=activities,
            streams=streams,
            wellness=wellness,
            sport_settings=settings,
        )
        reader.transformer.build(SOURCES)
    except SourceFailure as failure:
        with store.transaction() as tx:
            tx.set_batch(history.id, seq, BatchStatus.FAILED, failure.code, clock.now())
        log.warning("import batch %s failed: %s", seq, failure.code)
        return
    except Exception:
        with store.transaction() as tx:
            tx.set_batch(
                history.id, seq, BatchStatus.FAILED, "IMPORT_FAILED", clock.now()
            )
        raise
    with store.transaction() as tx:
        tx.set_batch(history.id, seq, BatchStatus.DONE, None, clock.now())
        history = tx.history(athlete_id)
    assert history is not None
    if not was_ready and history_ready(
        list(history.batches), day, parameters.history_ready_months
    ):
        bootstrap_threshold(store, reader.facts, clock, athlete_id)
    # This job still counts as running: queue the next batch directly. A failed batch
    # waits for "Réessayer" or the next sync; enqueue_batch is idempotent.
    following = first_unfinished(list(history.batches))
    if following is not None and following.status is BatchStatus.PENDING:
        jobs.enqueue_batch(athlete_id, following.seq)
