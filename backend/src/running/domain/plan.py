"""The Objectif, the Plan and its Séances as the app keeps them (FR-4 to FR-7, AD-21).

States of a Plan: generating → proposed (or failed) → active → cancelled or finished.
A proposed Plan is replaced by a newer one, or abandoned. One proposed and one active
Plan at most per athlete, enforced by the database too.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from running.domain.intensity import IntensityRef, PaceBand
from running.domain.plan_generation import Goal
from running.domain.recovery import Marks
from running.domain.session import PlannedBlock, SessionFormat, SessionType, Volume


class PlanStatus(StrEnum):
    GENERATING = "generating"
    FAILED = "failed"
    PROPOSED = "proposed"
    REPLACED = "replaced"
    ABANDONED = "abandoned"
    ACTIVE = "active"
    SUSPENDED = "suspended"  # « Plan en pause » (story 7.1)
    CANCELLED = "cancelled"
    FINISHED = "finished"


class WorkoutStatus(StrEnum):
    PLANNED = "planned"
    CANCELLED = "cancelled"
    DONE = "done"
    MISSED = "missed"


@dataclass(frozen=True)
class GoalRecord:
    id: UUID
    goal: Goal
    created_at: datetime


@dataclass(frozen=True)
class PlanRecord:
    id: UUID
    goal_id: UUID
    status: PlanStatus
    version: int
    pace_threshold_id: UUID
    parameter_set_id: UUID
    goal_pace: PaceBand
    hr_zones: tuple[int, ...]
    created_at: datetime
    method: str | None = None
    method_reason: str | None = None
    rationale: str | None = None
    realistic_time_s: int | None = None
    instructions: tuple[str, ...] = ()
    job_id: int | None = None
    step: str | None = None  # last step of the generation done (UX-DR16)
    error_code: str | None = None
    error_message: str | None = None
    replaces_id: UUID | None = None
    # A revision of the current Plan (stories 7.3, 7.4): its Séances replace the
    # coming ones of `revises_id`; the digest is the Plan it was generated against.
    revises_id: UUID | None = None
    revises_digest: str | None = None
    recovery: Marks | None = None  # Mode Reprise, frozen at generation (AD-28)
    proposed_at: datetime | None = None
    activated_at: datetime | None = None
    ended_at: datetime | None = None


@dataclass(frozen=True)
class StoredWorkout:
    id: UUID
    plan_id: UUID
    day: date
    kind: SessionType
    ref: IntensityRef
    volume: Volume
    purpose: str
    justification: str | None
    distance_m: int
    duration_s: int
    status: WorkoutStatus
    blocks: tuple[PlannedBlock, ...]
    snapshot: dict[str, Any] = field(default_factory=dict)

    @property
    def format(self) -> SessionFormat:
        """The format the AI gave it, kept in the snapshot; « classic » before."""
        return SessionFormat(str(self.snapshot.get("format", "classic")))


@dataclass(frozen=True)
class LlmCallRecord:
    usage: str
    model: str
    effort: str
    attempt: int
    input_tokens: int
    output_tokens: int
    cost_eur: float
    duration_s: float
    outcome: str
    job_id: int | None
    created_at: datetime


@dataclass(frozen=True)
class Publication:
    """A row of the outbox: a reference to a Séance, never a copy (AD-5)."""

    id: int
    workout_id: UUID
    operation: str  # upsert or delete
    attempts: int


@dataclass(frozen=True)
class PublicationStatus:
    ok: bool | None  # None: nothing published yet
    code: str | None
    last_published_at: datetime | None
    last_published_workout: UUID | None


# Why a Séance was cancelled, as the screens say it (story 4.11).
CANCEL_REASONS = {
    "athlete": "Annulée par toi.",
    "plan_stopped": "Plan arrêté.",
    "disruption": "Annulée : empêchement.",
    "sick": "Annulée : malade.",
    "injury": "Annulée : blessure.",
    "suspended": "Plan en pause.",
    "revised": "Remplacée par la révision.",
}
