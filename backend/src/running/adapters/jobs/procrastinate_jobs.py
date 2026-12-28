"""The Jobs port on Procrastinate: enqueue by task name, read the job tables (AD-6)."""

from uuid import UUID

import procrastinate
from procrastinate.exceptions import AlreadyEnqueued
from sqlalchemy import Engine, text

from running.adapters.jobs import names
from running.application.ports.jobs import JobState, JobStatus

_STATUS: dict[str, JobStatus] = {
    "todo": "queued",
    "doing": "running",
    "succeeded": "succeeded",
}
_ACTIVE = """
SELECT id FROM procrastinate_jobs
WHERE task_name = :task AND status IN ('todo', 'doing')
  AND args ->> 'athlete_id' = :athlete
ORDER BY id LIMIT 1
"""


class ProcrastinateJobs:
    def __init__(self, app: procrastinate.App, engine: Engine) -> None:
        self._app = app
        self._engine = engine

    def _active(self, task: str, athlete_id: UUID) -> int | None:
        with self._engine.connect() as connection:
            return connection.execute(
                text(_ACTIVE), {"task": task, "athlete": str(athlete_id)}
            ).scalar_one_or_none()

    def _defer(
        self, task: str, athlete_id: UUID, priority: int, **kwargs: object
    ) -> int:
        try:
            return self._app.configure_task(
                task,
                queue=names.LAKE_QUEUE,
                lock=names.LAKE_LOCK,
                lock_mode="mutex",
                queueing_lock=f"{task}:{athlete_id}",
                priority=priority,
            ).defer(athlete_id=str(athlete_id), **kwargs)
        except AlreadyEnqueued:
            found = self._active(task, athlete_id)
            if found is None:  # it started meanwhile and finished: ask again
                return self._defer(task, athlete_id, priority, **kwargs)
            return found

    def request_sync(self, athlete_id: UUID) -> int:
        found = self._active(names.SYNC, athlete_id)
        if found is not None:
            return found
        return self._defer(names.SYNC, athlete_id, names.SYNC_PRIORITY)

    def enqueue_batch(self, athlete_id: UUID, seq: int) -> int:
        return self._defer(
            names.IMPORT_BATCH, athlete_id, names.BATCH_PRIORITY, seq=seq
        )

    def active_sync(self, athlete_id: UUID) -> int | None:
        return self._active(names.SYNC, athlete_id)

    def active_batch(self, athlete_id: UUID) -> int | None:
        return self._active(names.IMPORT_BATCH, athlete_id)

    def enqueue_generation(self, athlete_id: UUID, plan_id: UUID) -> int:
        return self._app.configure_task(
            names.GENERATE_PLAN, queue=names.INTERACTIVE_QUEUE
        ).defer(athlete_id=str(athlete_id), plan_id=str(plan_id))

    def enqueue_feedback(self, athlete_id: UUID, icu_activity_id: str) -> int:
        return self._app.configure_task(
            names.FEEDBACK, queue=names.INTERACTIVE_QUEUE
        ).defer(athlete_id=str(athlete_id), icu_activity_id=icu_activity_id)

    def enqueue_ai_edit(self, athlete_id: UUID, instruction: str) -> int:
        return self._app.configure_task(
            names.AI_EDIT, queue=names.INTERACTIVE_QUEUE
        ).defer(athlete_id=str(athlete_id), instruction=instruction)

    def request_publication(self, athlete_id: UUID) -> int:
        try:
            return self._app.configure_task(
                names.PUBLISH,
                queue=names.INTERACTIVE_QUEUE,
                lock=names.PUBLISH_LOCK,
                queueing_lock=f"{names.PUBLISH}:{athlete_id}",
            ).defer(athlete_id=str(athlete_id))
        except AlreadyEnqueued:
            # The queued one will send the new rows too.
            found = self._active(names.PUBLISH, athlete_id)
            return found if found is not None else self.request_publication(athlete_id)

    def state(self, job_id: int) -> JobState | None:
        with self._engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT j.id, j.task_name, j.status, p.steps_done, p.steps_total,"
                    " p.step, p.error_code FROM procrastinate_jobs j"
                    " LEFT JOIN job_progress p ON p.job_id = j.id WHERE j.id = :id"
                ),
                {"id": job_id},
            ).one_or_none()
        if row is None:
            return None
        return JobState(
            job_id=row.id,
            kind=row.task_name.removeprefix(f"{names.NAMESPACE}:"),
            status=_STATUS.get(row.status, "failed"),
            steps_done=row.steps_done or 0,
            steps_total=row.steps_total or 0,
            step=row.step,
            error_code=row.error_code,
        )
