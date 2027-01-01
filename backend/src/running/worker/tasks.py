"""Tasks of the worker (AD-6). They only call use cases; running.bootstrap.worker plugs
the adapters in through configure()."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

import procrastinate

from running.application.ai_edit import run_ai_edit
from running.application.backup import run_backup, run_maintenance
from running.application.feedback import run_feedback
from running.application.history_import import Reader, run_batch
from running.application.plans import run_generation
from running.application.ports.backup import Backup, LakeMaintenance
from running.application.ports.calendar import Calendar
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.llm import Llm
from running.application.ports.store import Store
from running.application.publication import publish_pending
from running.application.sync import daily_sync_due, request_sync, run_sync

log = logging.getLogger(__name__)

NAMESPACE = "running"
LAKE = {"queue": "lake", "lock": "lake", "lock_mode": "mutex"}
INTERACTIVE = {"queue": "interactive"}

tasks = procrastinate.Blueprint()


@dataclass(frozen=True)
class WorkerServices:
    store: Store
    jobs: Jobs
    clock: Clock
    reader: Callable[[UUID], Reader]  # source with the athlete's key, lake writers
    current_athlete: Callable[[], UUID]
    facts: DecisionFacts
    llm: Callable[[], Llm]
    calendar: Callable[[UUID], Calendar]  # with the athlete's key
    # A deployment setting, read by the publication task only (AD-5).
    publication_enabled: bool
    backup: Callable[[], Backup]
    maintenance: Callable[[], LakeMaintenance]


_services: WorkerServices | None = None


def configure(services: WorkerServices) -> None:
    global _services
    _services = services


def _s() -> WorkerServices:
    if _services is None:
        raise RuntimeError("running.worker.tasks is not configured")
    return _services


@tasks.task(name="import_batch", pass_context=True, **LAKE)
def import_batch(context: procrastinate.JobContext, athlete_id: str, seq: int) -> None:
    s = _s()
    athlete = UUID(athlete_id)
    run_batch(s.store, s.reader(athlete), s.jobs, s.clock, athlete, seq)


@tasks.task(name="sync", pass_context=True, **LAKE)
def sync(context: procrastinate.JobContext, athlete_id: str) -> None:
    s = _s()
    athlete = UUID(athlete_id)
    assert context.job.id is not None
    run_sync(s.store, s.reader(athlete), s.jobs, s.clock, athlete, context.job.id)


@tasks.task(name="generate_plan", pass_context=True, **INTERACTIVE)
def generate_plan(
    context: procrastinate.JobContext, athlete_id: str, plan_id: str
) -> None:
    """The LLM cycle, at most 5 minutes (AD-7): never behind a lake job (AD-6)."""
    s = _s()
    athlete = UUID(athlete_id)
    run_generation(
        s.store, s.facts, s.llm(), s.clock, athlete, UUID(plan_id), context.job.id
    )


@tasks.task(name="feedback", pass_context=True, **INTERACTIVE)
def feedback(
    context: procrastinate.JobContext, athlete_id: str, icu_activity_id: str
) -> None:
    """The Feedback cycle, at most 90 s (AD-7, NFR9): never behind a lake job."""
    s = _s()
    run_feedback(
        s.store,
        s.facts,
        s.llm(),
        s.clock,
        UUID(athlete_id),
        icu_activity_id,
        context.job.id,
    )


@tasks.task(name="ai_edit", pass_context=True, **INTERACTIVE)
def ai_edit(
    context: procrastinate.JobContext, athlete_id: str, instruction: str
) -> None:
    """« Demander un changement à l'IA »: 3 attempts within 90 s (story 6.7)."""
    s = _s()
    run_ai_edit(
        s.store,
        s.facts,
        s.llm(),
        s.clock,
        UUID(athlete_id),
        instruction,
        context.job.id,
    )


@tasks.task(name="publish", queue="interactive", lock="publish")
def publish(athlete_id: str) -> None:
    """Send the outbox to intervals.icu (AD-5)."""
    s = _s()
    athlete = UUID(athlete_id)
    publish_pending(
        s.store,
        lambda: s.calendar(athlete),
        s.clock,
        athlete,
        s.publication_enabled,
    )


@tasks.periodic(cron="*/15 * * * *", periodic_id="publish_pending")
@tasks.task(name="publish_retry", queue="interactive", lock="publish")
def publish_retry(timestamp: int) -> None:
    """Rows left by an outage leave when intervals.icu answers again (story 3.15)."""
    s = _s()
    athlete = s.current_athlete()
    publish_pending(
        s.store,
        lambda: s.calendar(athlete),
        s.clock,
        athlete,
        s.publication_enabled,
    )


@tasks.periodic(cron="0 * * * *", periodic_id="daily_sync")
@tasks.task(name="daily_sync", queue="lake")
def daily_sync(timestamp: int) -> None:
    """Every hour; the sync is queued once a day, from 03:00 local time (AD-20)."""
    s = _s()
    athlete = s.current_athlete()
    if daily_sync_due(s.store, s.clock, athlete):
        request_sync(s.jobs, athlete)


@tasks.periodic(cron="30 1 * * *", periodic_id="nightly_backup")
@tasks.task(name="backup", **LAKE)
def backup(timestamp: int) -> None:
    """Every night, under the lake lock: never during a sync nor the maintenance."""
    s = _s()
    run_backup(s.store, s.backup(), s.clock)


@tasks.periodic(cron="30 2 * * 0", periodic_id="weekly_lake_maintenance")
@tasks.task(name="lake_maintenance", **LAKE)
def lake_maintenance(timestamp: int) -> None:
    """Every Sunday, under the lake lock too (AR41)."""
    s = _s()
    run_maintenance(s.store, s.maintenance(), s.clock)


@tasks.periodic(cron="*/10 * * * *", periodic_id="retry_stalled")
@tasks.task(name="retry_stalled", queue="lake", pass_context=True)
async def retry_stalled(context: procrastinate.JobContext, timestamp: int) -> None:
    """Jobs left running by a stopped worker go back in the queue (AD-6)."""
    stalled = await context.app.job_manager.get_stalled_jobs()
    for job in stalled:
        log.warning("retrying stalled job %s (%s)", job.id, job.task_name)
        await context.app.job_manager.retry_job(job)
