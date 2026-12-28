"""Long jobs on Procrastinate (AD-6): the api enqueues, the worker runs."""

from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

type JobStatus = Literal["queued", "running", "succeeded", "failed"]


@dataclass(frozen=True)
class JobState:
    job_id: int
    kind: str
    status: JobStatus
    steps_done: int
    steps_total: int
    step: str | None
    error_code: str | None


class Jobs(Protocol):
    def request_sync(self, athlete_id: UUID) -> int:
        """The queued or running sync if there is one, else a new one (idempotent)."""
        ...

    def enqueue_batch(self, athlete_id: UUID, seq: int) -> int:
        """One import batch, below any sync in priority."""
        ...

    def active_sync(self, athlete_id: UUID) -> int | None:
        """The sync queued or running, if any; never starts one."""
        ...

    def active_batch(self, athlete_id: UUID) -> int | None:
        """The import batch job queued or running, if any."""
        ...

    def enqueue_generation(self, athlete_id: UUID, plan_id: UUID) -> int:
        """Generate this Plan, on the interactive queue (FR-5)."""
        ...

    def enqueue_feedback(self, athlete_id: UUID, icu_activity_id: str) -> int:
        """The Feedback of this run, on the interactive queue (FR14)."""
        ...

    def enqueue_ai_edit(self, athlete_id: UUID, instruction: str) -> int:
        """« Demander un changement à l'IA », on the interactive queue (FR22)."""
        ...

    def request_publication(self, athlete_id: UUID) -> int:
        """Send the pending outbox rows; one publication queued at a time (AD-5)."""
        ...

    def state(self, job_id: int) -> JobState | None: ...
