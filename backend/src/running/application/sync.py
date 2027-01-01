"""The sync (FR-1, FR-3, FR-11, AD-6): new runs in, then the transformations."""

import logging
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from running.application import (
    cap_breach,
    overload,
    pace_review,
    recovery_exit,
    revision_advice,
)
from running.application.advance_calendar import advance_calendar
from running.application.attachment import attach_runs
from running.application.calendar_day import today
from running.application.compliance import evaluate_compliances
from running.application.history_import import (
    SOURCES,
    Reader,
    fetch_period,
    resume_import,
)
from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.jobs import Jobs
from running.application.ports.source import SourceFailure
from running.application.ports.store import Store, SyncStatus
from running.domain.local_date import local_date
from running.domain.parameters import Parameters

log = logging.getLogger(__name__)

KIND = "sync"
STEPS = ("ingestion", "transformation", "attachment")
DAILY_HOUR = 3  # 03:00, local time of the athlete (AD-20)


def request_sync(jobs: Jobs, athlete_id: UUID) -> int:
    """POST /sync: the sync already queued or running, else a new one (AR24)."""
    return jobs.request_sync(athlete_id)


def run_sync(
    store: Store,
    reader: Reader,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    job_id: int,
) -> None:
    """The job. An unexpected error (dbt, the lake) is said in Synchro too: never a ✅
    left by the sync before."""
    try:
        _run_sync(store, reader, jobs, clock, athlete_id, job_id)
    except Exception:
        with store.transaction() as tx:
            previous = tx.sync_status(athlete_id)
        last_success = previous.last_sync_at if previous else None
        _save_status(
            store, clock, athlete_id, SyncStatus(False, "SYNC_FAILED", last_success)
        )
        raise


def _run_sync(
    store: Store,
    reader: Reader,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    job_id: int,
) -> None:
    def progress(done: int, error: str | None = None) -> None:
        step = STEPS[done] if done < len(STEPS) else None
        with store.transaction() as tx:
            tx.save_progress(
                job_id, athlete_id, KIND, done, len(STEPS), step, error, clock.now()
            )

    done = 0
    progress(done)
    with store.transaction() as tx:
        history = tx.history(athlete_id)
        previous = tx.sync_status(athlete_id)
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
    last_success = previous.last_sync_at if previous else None
    try:
        if history is not None:
            oldest = _window_start(history.started_at, last_success, parameters)
            streams_since = day - timedelta(days=parameters.stream_depth_days)
            activities, streams, wellness = fetch_period(
                reader.source, oldest, day, streams_since
            )
            listed = {str(a["id"]) for a in activities}
            absent = sorted(reader.facts.activity_ids(oldest, day) - listed)
            reader.bronze.append(
                clock.now(),
                activities=activities,
                streams=streams,
                wellness=wellness,
                sport_settings=[reader.source.run_settings()],
                absent_activity_ids=absent,
            )
        done = 1
        progress(done)
        if history is not None:
            reader.transformer.build(SOURCES)
    except SourceFailure as failure:
        # last_sync_at stays the last successful one.
        _save_status(
            store, clock, athlete_id, SyncStatus(False, failure.code, last_success)
        )
        progress(done, failure.code)  # steps never go back (AD-6)
        log.warning("sync failed: %s", failure.code)
        return
    if history is None:
        progress(len(STEPS))  # nothing to receive before the import (onboarding)
        return
    _save_status(store, clock, athlete_id, SyncStatus(True, None, clock.now()))
    progress(2)
    # Detection and attachment, after the transformations (AD-6, AD-22).
    attach_runs(store, reader.facts, clock, athlete_id)
    evaluate_compliances(store, reader.facts, clock, athlete_id)
    advance_calendar(store, clock, athlete_id)
    cap_breach.review(store, reader.facts, clock, athlete_id)  # story 6.6
    recovery_exit.review(store, reader.facts, clock, athlete_id)  # story 7.8
    pace_review.review(store, reader.facts, clock, athlete_id)  # story 8.5
    revision_advice.review(store, reader.facts, clock, athlete_id)  # story 7.9
    overload.evaluate(store, reader.facts, clock, athlete_id)  # story 8.2
    progress(len(STEPS))
    # An import batch left unfinished goes back in the queue, below this sync (AD-2).
    resume_import(store, jobs, clock, athlete_id)


def _window_start(
    import_started_at: datetime, last_success: datetime | None, parameters: Parameters
) -> date:
    """A few days before the last success (else the import start): late uploads, edits
    and deletions of recent runs are seen, and the window does not grow with the
    history. The import batches cover what is older."""
    since = last_success or import_started_at
    overlap = timedelta(days=parameters.sync_overlap_days)
    return local_date(since, ZoneInfo("UTC")) - overlap


def _save_status(
    store: Store, clock: Clock, athlete_id: UUID, status: SyncStatus
) -> None:
    with store.transaction() as tx:
        tx.save_sync_status(athlete_id, status, clock.now())


def daily_sync_due(store: Store, clock: Clock, athlete_id: UUID) -> bool:
    """True from 03:00 of the athlete's local time (AD-20) until a sync succeeds: a
    server stopped or a source down at 03:00 is caught up in the next hours."""
    with store.transaction() as tx:
        profile = tx.profile(athlete_id)
        status = tx.sync_status(athlete_id)
    if profile is None:
        return False
    now = clock.now().astimezone(ZoneInfo(profile.timezone))
    if now.hour < DAILY_HOUR:
        return False
    due_at = now.replace(hour=DAILY_HOUR, minute=0, second=0, microsecond=0)
    last = status.last_sync_at if status else None
    return last is None or last < due_at
