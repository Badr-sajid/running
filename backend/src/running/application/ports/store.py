"""The app database, one transaction per use case (AR21)."""

from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from running.domain.attachment import Attachment
from running.domain.backup import Chore, ChoreRun
from running.domain.compliance import StoredCompliance
from running.domain.feedback import Feedback
from running.domain.feeling import Feeling, GivenFeeling
from running.domain.history import Batch, BatchStatus, HistoryImport
from running.domain.overload import Dated, Episode
from running.domain.pace_threshold import ThresholdStatus, ThresholdVersion
from running.domain.parameters import Parameters
from running.domain.plan import (
    GoalRecord,
    LlmCallRecord,
    PlanRecord,
    PlanStatus,
    Publication,
    PublicationStatus,
    StoredWorkout,
    WorkoutStatus,
)
from running.domain.proposal import Proposal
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

    def parameters_version(self, athlete_id: UUID) -> int:
        """The number of the current version, 0 before the first."""
        ...

    def parameters(self, parameter_set_id: UUID) -> Parameters | None:
        """A given version, such as the one a Plan was generated with (AR16)."""
        ...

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

    # goal, plan, workout (FR-4 to FR-7, AD-21)
    def add_goal(self, athlete_id: UUID, goal: GoalRecord) -> None: ...

    def goal(self, goal_id: UUID) -> GoalRecord | None: ...

    def latest_goal(self, athlete_id: UUID) -> GoalRecord | None: ...

    def add_plan(self, athlete_id: UUID, plan: PlanRecord) -> None: ...

    def plan(self, plan_id: UUID, *, for_update: bool = False) -> PlanRecord | None: ...

    def plans(
        self,
        athlete_id: UUID,
        statuses: frozenset[PlanStatus],
        *,
        for_update: bool = False,
    ) -> list[PlanRecord]:
        """Newest first."""
        ...

    def save_plan(self, plan: PlanRecord) -> None:
        """Every field of an existing Plan, its status included."""
        ...

    def save_workouts(self, plan_id: UUID, workouts: list[StoredWorkout]) -> None:
        """Insert new Séances, or replace those with the same id, Blocs included."""
        ...

    def workouts(self, plan_id: UUID) -> list[StoredWorkout]:
        """Oldest first."""
        ...

    def workout(self, workout_id: UUID) -> StoredWorkout | None: ...

    # publication_outbox (AD-5)
    def enqueue_publication(
        self, athlete_id: UUID, workout_id: UUID, operation: str, at: datetime
    ) -> None: ...

    def pending_publications(
        self, athlete_id: UUID, limit: int
    ) -> list[Publication]: ...

    def publication_done(self, publication_id: int, at: datetime) -> None: ...

    def publication_failed(self, publication_id: int, code: str) -> None: ...

    def publication_status(self, athlete_id: UUID) -> PublicationStatus: ...

    def save_publication_status(
        self, athlete_id: UUID, status: PublicationStatus, at: datetime
    ) -> None: ...

    # llm_call (AD-7, NFR4)
    # attachments (AD-22): written by attach_runs only
    def attachments(self, athlete_id: UUID) -> list[Attachment]: ...

    def save_attachments(
        self, athlete_id: UUID, attachments: list[Attachment], at: datetime
    ) -> None:
        """Upsert, in the given order: a freed holder goes before its successor."""
        ...

    def set_workout_status(self, workout_id: UUID, status: WorkoutStatus) -> None: ...

    # The Bilan of a Plan (story 5.4): written once, never changed
    def review(self, plan_id: UUID) -> dict | None: ...

    def save_review(
        self, athlete_id: UUID, plan_id: UUID, body: dict, at: datetime
    ) -> None: ...

    # Proposals (AD-4): at most one open of each kind
    def proposals(
        self, athlete_id: UUID, *, open_only: bool = True
    ) -> list[Proposal]: ...

    def proposal(self, proposal_id: UUID) -> Proposal | None: ...

    def save_proposal(self, athlete_id: UUID, proposal: Proposal) -> None:
        """Upsert by id."""
        ...

    # Backup and lake maintenance (story 4.14): kept when the trial is erased
    def record_chore(self, run: ChoreRun) -> None: ...

    def last_chore(self, chore: Chore, *, ok: bool | None = None) -> ChoreRun | None:
        """The latest run, or the latest with that outcome."""
        ...

    # « Mes notes » (story 4.19): never read by a prompt nor written to a log
    def note(self, athlete_id: UUID, icu_activity_id: str) -> str | None: ...

    def save_note(
        self, athlete_id: UUID, icu_activity_id: str, text: str, at: datetime
    ) -> None: ...

    # Feedback (AD-7, AD-23): one per run, created with its Ressenti
    def feedback(self, athlete_id: UUID, icu_activity_id: str) -> Feedback | None: ...

    def save_feedback(self, athlete_id: UUID, feedback: Feedback) -> None:
        """Upsert."""
        ...

    # Conformité (AD-22): one per run
    def compliances(self, athlete_id: UUID) -> list[StoredCompliance]: ...

    def save_compliance(
        self,
        athlete_id: UUID,
        compliance: StoredCompliance,
        parameter_set_id: UUID,
        at: datetime,
    ) -> None:
        """Upsert: written again only when the run's Séance changed."""
        ...

    # Ressenti (AD-23): insert only; a run with one has a locked attachment
    def feeling(
        self, athlete_id: UUID, icu_activity_id: str
    ) -> GivenFeeling | None: ...

    def add_feeling(self, athlete_id: UUID, feeling: GivenFeeling) -> None:
        """Insert, or nothing if this run already has one."""
        ...

    def feelings(self, athlete_id: UUID) -> list[tuple[str, Feeling]]:
        """Every Ressenti, in the order of their runs (AD-29)."""
        ...

    # calibration_episode (AD-29): dated by Badr, never in the repository
    def calibration_episodes(self, athlete_id: UUID) -> list[Dated]: ...

    def add_calibration_episode(
        self, athlete_id: UUID, episode: Dated, at: datetime
    ) -> None: ...

    def remove_calibration_episode(self, athlete_id: UUID, episode_id: UUID) -> bool:
        """False if there was no such episode."""
        ...

    # overload_episode (AD-29)
    def overload_episodes(self, athlete_id: UUID) -> list[Episode]:
        """Oldest first."""
        ...

    def save_overload_episode(
        self,
        athlete_id: UUID,
        episode: Episode,
        parameter_set_id: UUID,
        at: datetime,
    ) -> None:
        """Upsert by id."""
        ...

    def erase_trial_state(self, athlete_id: UUID) -> None:
        """AR73: the Profil validation, thresholds, Objectifs, Plans, attachments
        and publication requests go; the imported history and the costs stay."""
        ...

    def add_llm_call(self, athlete_id: UUID, call: LlmCallRecord) -> None: ...

    def llm_calls_since(
        self, athlete_id: UUID, since: datetime
    ) -> list[LlmCallRecord]: ...


class Store(Protocol):
    def transaction(self) -> AbstractContextManager[Tx]: ...
