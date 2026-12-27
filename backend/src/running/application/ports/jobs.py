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

    def state(self, job_id: int) -> JobState | None: ...
