"""The app database behind the Store port: one connection, one transaction (AR21)."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Connection, Engine, delete, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as upsert

from running.adapters.persistence import tables as t
from running.application.ports.store import SyncStatus
from running.domain.attachment import Attachment, AttachmentStatus, Reason
from running.domain.backup import Chore, ChoreRun
from running.domain.compliance import Code as ComplianceCode
from running.domain.compliance import Compliance, StoredCompliance
from running.domain.compliance import Status as ComplianceStatus
from running.domain.compliance import from_json as compliance_steps
from running.domain.compliance import to_json as compliance_json
from running.domain.feedback import (
    FailureCause,
    Feedback,
    FeedbackStatus,
    FeedbackText,
)
from running.domain.feeling import Feeling, GivenFeeling
from running.domain.history import Batch, BatchStatus, HistoryImport
from running.domain.intensity import HrBand, IntensityRef, PaceBand
from running.domain.overload import Dated, Episode, Measured
from running.domain.pace_threshold import Origin, ThresholdStatus, ThresholdVersion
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
from running.domain.plan_generation import Goal
from running.domain.proposal import Proposal, ProposalKind, ProposalStatus
from running.domain.recovery import Marks
from running.domain.runner_profile import RunnerProfile, Unavailability
from running.domain.session import (
    PlannedBlock,
    PlannedRepeat,
    PlannedStep,
    SessionType,
    Volume,
    VolumeUnit,
)
from running.domain.workout import StepKind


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

    def parameters_version(self, athlete_id: UUID) -> int:
        p = t.parameter_set
        found = self._c.execute(
            select(func.max(p.c.version)).where(p.c.athlete_id == athlete_id)
        ).scalar()
        return found or 0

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

    def parameters(self, parameter_set_id: UUID) -> Parameters | None:
        row = self._c.execute(
            select(t.parameter_set.c["values"]).where(
                t.parameter_set.c.id == parameter_set_id
            )
        ).one_or_none()
        return Parameters.from_json(row.values) if row else None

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
        if row is None or row.reception_ok is None:
            return None  # no sync yet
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

    # goal
    def add_goal(self, athlete_id: UUID, goal: GoalRecord) -> None:
        g = goal.goal
        self._c.execute(
            insert(t.goal).values(
                id=goal.id,
                athlete_id=athlete_id,
                distance_m=g.distance_m,
                time_s=g.time_s,
                target_on=g.target_day,
                max_sessions_per_week=g.max_sessions_per_week,
                secondary=list(g.secondary),
                created_at=goal.created_at,
                race=g.race,
            )
        )

    def goal(self, goal_id: UUID) -> GoalRecord | None:
        row = self._c.execute(
            select(t.goal).where(t.goal.c.id == goal_id)
        ).one_or_none()
        return _goal(row) if row else None

    def latest_goal(self, athlete_id: UUID) -> GoalRecord | None:
        row = self._c.execute(
            select(t.goal)
            .where(t.goal.c.athlete_id == athlete_id)
            .order_by(t.goal.c.created_at.desc())
            .limit(1)
        ).one_or_none()
        return _goal(row) if row else None

    # plan
    def add_plan(self, athlete_id: UUID, plan: PlanRecord) -> None:
        self._c.execute(insert(t.plan).values(athlete_id=athlete_id, **_plan_row(plan)))

    def plan(self, plan_id: UUID, *, for_update: bool = False) -> PlanRecord | None:
        query = select(t.plan).where(t.plan.c.id == plan_id)
        row = self._c.execute(
            query.with_for_update() if for_update else query
        ).one_or_none()
        return _plan(row) if row else None

    def plans(
        self,
        athlete_id: UUID,
        statuses: frozenset[PlanStatus],
        *,
        for_update: bool = False,
    ) -> list[PlanRecord]:
        query = (
            select(t.plan)
            .where(
                t.plan.c.athlete_id == athlete_id,
                t.plan.c.status.in_([s.value for s in statuses]),
            )
            .order_by(t.plan.c.created_at.desc())
        )
        rows = self._c.execute(query.with_for_update() if for_update else query)
        return [_plan(row) for row in rows]

    def save_plan(self, plan: PlanRecord) -> None:
        values = _plan_row(plan)
        values.pop("id")
        self._c.execute(update(t.plan).where(t.plan.c.id == plan.id).values(**values))

    # workout and step
    def save_workouts(self, plan_id: UUID, workouts: list[StoredWorkout]) -> None:
        for w in workouts:
            row = {
                "plan_id": plan_id,
                "day": w.day,
                "kind": w.kind.value,
                "intensity_ref": w.ref.value,
                "volume_amount": w.volume.amount,
                "volume_unit": w.volume.unit.value,
                "purpose": w.purpose,
                "justification": w.justification,
                "distance_m": w.distance_m,
                "duration_s": w.duration_s,
                "status": w.status.value,
                "snapshot": w.snapshot,
            }
            self._c.execute(
                upsert(t.workout)
                .values(id=w.id, **row)
                .on_conflict_do_update(index_elements=["id"], set_=row)
            )
            self._c.execute(delete(t.step).where(t.step.c.workout_id == w.id))
            self._c.execute(insert(t.step), _step_rows(w.id, w.blocks))

    def workouts(self, plan_id: UUID) -> list[StoredWorkout]:
        rows = self._c.execute(
            select(t.workout)
            .where(t.workout.c.plan_id == plan_id)
            .order_by(t.workout.c.day)
        ).all()
        return self._with_steps(rows)

    def workout(self, workout_id: UUID) -> StoredWorkout | None:
        rows = self._c.execute(
            select(t.workout).where(t.workout.c.id == workout_id)
        ).all()
        found = self._with_steps(rows)
        return found[0] if found else None

    def _with_steps(self, rows) -> list[StoredWorkout]:
        if not rows:
            return []
        steps = self._c.execute(
            select(t.step)
            .where(t.step.c.workout_id.in_([r.id for r in rows]))
            .order_by(t.step.c.workout_id, t.step.c.seq)
        ).all()
        by: dict[UUID, list] = {}
        for s in steps:
            by.setdefault(s.workout_id, []).append(s)
        return [_workout(r, _blocks(by.get(r.id, []))) for r in rows]

    # publication_outbox
    def enqueue_publication(
        self, athlete_id: UUID, workout_id: UUID, operation: str, at: datetime
    ) -> None:
        self._c.execute(
            insert(t.publication_outbox).values(
                athlete_id=athlete_id,
                workout_id=workout_id,
                operation=operation,
                created_at=at,
            )
        )

    def pending_publications(self, athlete_id: UUID, limit: int) -> list[Publication]:
        o = t.publication_outbox
        rows = self._c.execute(
            select(o.c.id, o.c.workout_id, o.c.operation, o.c.attempts)
            .where(o.c.athlete_id == athlete_id, o.c.sent_at.is_(None))
            .order_by(o.c.id)
            .limit(limit)
        ).all()
        return [Publication(*row) for row in rows]

    def publication_done(self, publication_id: int, at: datetime) -> None:
        o = t.publication_outbox
        self._c.execute(
            update(o)
            .where(o.c.id == publication_id)
            .values(sent_at=at, error_code=None)
        )

    def publication_failed(self, publication_id: int, code: str) -> None:
        o = t.publication_outbox
        self._c.execute(
            update(o)
            .where(o.c.id == publication_id)
            .values(attempts=o.c.attempts + 1, error_code=code)
        )

    def publication_status(self, athlete_id: UUID) -> PublicationStatus:
        s = t.sync_status
        row = self._c.execute(
            select(
                s.c.publication_ok,
                s.c.publication_code,
                s.c.last_published_at,
                s.c.last_published_workout,
            ).where(s.c.athlete_id == athlete_id)
        ).one_or_none()
        return (
            PublicationStatus(*row)
            if row
            else PublicationStatus(None, None, None, None)
        )

    def save_publication_status(
        self, athlete_id: UUID, status: PublicationStatus, at: datetime
    ) -> None:
        values = {
            "publication_ok": status.ok,
            "publication_code": status.code,
            "last_published_at": status.last_published_at,
            "last_published_workout": status.last_published_workout,
            "updated_at": at,
        }
        self._c.execute(
            upsert(t.sync_status)
            .values(athlete_id=athlete_id, **values)
            .on_conflict_do_update(index_elements=["athlete_id"], set_=values)
        )

    # llm_call
    def attachments(self, athlete_id: UUID) -> list[Attachment]:
        c, f = t.run_attachment, t.feeling
        given = (
            select(f.c.icu_activity_id)
            .where(f.c.athlete_id == c.c.athlete_id)
            .where(f.c.icu_activity_id == c.c.icu_activity_id)
            .exists()
        )
        rows = self._c.execute(
            select(c, given.label("locked"))
            .where(c.c.athlete_id == athlete_id)
            .order_by(c.c.started_at)
        ).all()
        return [
            Attachment(
                r.icu_activity_id,
                r.started_at,
                r.day,
                r.distance_m,
                r.workout_id,
                AttachmentStatus(r.status),
                Reason(r.reason) if r.reason else None,
                r.locked,
            )
            for r in rows
        ]

    def save_attachments(
        self, athlete_id: UUID, attachments: list[Attachment], at: datetime
    ) -> None:
        c = t.run_attachment
        for a in attachments:  # one by one: the one-holder index sees each step
            values = {
                "started_at": a.started_at,
                "day": a.day,
                "distance_m": a.distance_m,
                "workout_id": a.workout_id,
                "status": a.status.value,
                "reason": a.reason.value if a.reason else None,
                "decided_at": at,
            }
            self._c.execute(
                upsert(c)
                .values(
                    athlete_id=athlete_id, icu_activity_id=a.icu_activity_id, **values
                )
                .on_conflict_do_update(
                    index_elements=[c.c.athlete_id, c.c.icu_activity_id], set_=values
                )
            )

    def review(self, plan_id: UUID) -> dict | None:
        r = t.plan_review
        return self._c.execute(
            select(r.c.body).where(r.c.plan_id == plan_id)
        ).scalar_one_or_none()

    def save_review(
        self, athlete_id: UUID, plan_id: UUID, body: dict, at: datetime
    ) -> None:
        self._c.execute(
            upsert(t.plan_review)
            .values(plan_id=plan_id, athlete_id=athlete_id, body=body, computed_at=at)
            .on_conflict_do_nothing(index_elements=[t.plan_review.c.plan_id])
        )

    def proposals(self, athlete_id: UUID, *, open_only: bool = True) -> list[Proposal]:
        p = t.proposal
        query = select(p).where(p.c.athlete_id == athlete_id)
        if open_only:
            query = query.where(p.c.status == ProposalStatus.OPEN.value)
        rows = self._c.execute(query.order_by(p.c.created_at)).mappings()
        return [_proposal(r) for r in rows]

    def proposal(self, proposal_id: UUID) -> Proposal | None:
        p = t.proposal
        row = self._c.execute(select(p).where(p.c.id == proposal_id)).mappings().first()
        return _proposal(row) if row else None

    def save_proposal(self, athlete_id: UUID, proposal: Proposal) -> None:
        values = {
            "kind": proposal.kind.value,
            "status": proposal.status.value,
            "plan_id": proposal.plan_id,
            "payload": proposal.payload,
            "proposed_on": proposal.proposed_on,
            "created_at": proposal.created_at,
            "base_plan_version": proposal.base_plan_version,
            "dismissed_at": proposal.dismissed_at,
            "decided_at": proposal.decided_at,
        }
        self._c.execute(
            upsert(t.proposal)
            .values(id=proposal.id, athlete_id=athlete_id, **values)
            .on_conflict_do_update(index_elements=[t.proposal.c.id], set_=values)
        )

    def record_chore(self, run: ChoreRun) -> None:
        self._c.execute(
            insert(t.chore_run).values(
                chore=run.chore.value,
                started_at=run.started_at,
                finished_at=run.finished_at,
                ok=run.ok,
                cause=run.cause,
            )
        )

    def last_chore(self, chore: Chore, *, ok: bool | None = None) -> ChoreRun | None:
        c = t.chore_run
        query = select(c).where(c.c.chore == chore.value)
        if ok is not None:
            query = query.where(c.c.ok == ok)
        row = self._c.execute(
            query.order_by(c.c.finished_at.desc(), c.c.id.desc()).limit(1)
        ).first()
        if row is None:
            return None
        return ChoreRun(chore, row.started_at, row.finished_at, row.ok, row.cause)

    def note(self, athlete_id: UUID, icu_activity_id: str) -> str | None:
        n = t.run_note
        return self._c.execute(
            select(n.c.text).where(
                n.c.athlete_id == athlete_id, n.c.icu_activity_id == icu_activity_id
            )
        ).scalar_one_or_none()

    def save_note(
        self, athlete_id: UUID, icu_activity_id: str, text: str, at: datetime
    ) -> None:
        n = t.run_note
        self._c.execute(
            upsert(n)
            .values(
                athlete_id=athlete_id,
                icu_activity_id=icu_activity_id,
                text=text,
                updated_at=at,
            )
            .on_conflict_do_update(
                index_elements=[n.c.athlete_id, n.c.icu_activity_id],
                set_={"text": text, "updated_at": at},
            )
        )

    def feedback(self, athlete_id: UUID, icu_activity_id: str) -> Feedback | None:
        f = t.feedback
        r = self._c.execute(
            select(f).where(
                f.c.athlete_id == athlete_id, f.c.icu_activity_id == icu_activity_id
            )
        ).one_or_none()
        if r is None:
            return None
        return Feedback(
            r.icu_activity_id,
            FeedbackStatus(r.status),
            FeedbackText(r.strength, r.improvement, r.consequence)
            if r.strength is not None
            else None,
            FailureCause(r.failure_cause) if r.failure_cause else None,
            r.relaunch_count,
            r.job_id,
            r.updated_at,
            r.parameter_set_id,
        )

    def save_feedback(self, athlete_id: UUID, feedback: Feedback) -> None:
        f, text_ = t.feedback, feedback.text
        values = {
            "status": feedback.status.value,
            "strength": text_.strength if text_ else None,
            "improvement": text_.improvement if text_ else None,
            "consequence": text_.consequence if text_ else None,
            "failure_cause": feedback.failure_cause.value
            if feedback.failure_cause
            else None,
            "relaunch_count": feedback.relaunch_count,
            "job_id": feedback.job_id,
            "parameter_set_id": feedback.parameter_set_id,
            "updated_at": feedback.updated_at,
        }
        self._c.execute(
            upsert(f)
            .values(
                athlete_id=athlete_id,
                icu_activity_id=feedback.icu_activity_id,
                **values,
            )
            .on_conflict_do_update(
                index_elements=[f.c.athlete_id, f.c.icu_activity_id], set_=values
            )
        )

    def compliances(self, athlete_id: UUID) -> list[StoredCompliance]:
        c = t.compliance
        rows = self._c.execute(select(c).where(c.c.athlete_id == athlete_id)).all()
        return [
            StoredCompliance(
                r.icu_activity_id,
                r.workout_id,
                Compliance(
                    ComplianceStatus(r.status),
                    ComplianceCode(r.code) if r.code else None,
                    compliance_steps(r.steps),
                    r.score_pct,
                    r.respected,
                    r.raw_pace,
                ),
            )
            for r in rows
        ]

    def save_compliance(
        self,
        athlete_id: UUID,
        compliance: StoredCompliance,
        parameter_set_id: UUID,
        at: datetime,
    ) -> None:
        c, r = t.compliance, compliance.result
        values = {
            "workout_id": compliance.workout_id,
            "status": r.status.value,
            "code": r.code.value if r.code else None,
            "score_pct": r.score_pct,
            "respected": r.respected,
            "raw_pace": r.raw_pace,
            "steps": compliance_json(r.steps),
            "parameter_set_id": parameter_set_id,
            "computed_at": at,
        }
        self._c.execute(
            upsert(c)
            .values(
                athlete_id=athlete_id,
                icu_activity_id=compliance.icu_activity_id,
                **values,
            )
            .on_conflict_do_update(
                index_elements=[c.c.athlete_id, c.c.icu_activity_id], set_=values
            )
        )

    def feeling(self, athlete_id: UUID, icu_activity_id: str) -> GivenFeeling | None:
        f = t.feeling
        row = self._c.execute(
            select(f)
            .where(f.c.athlete_id == athlete_id)
            .where(f.c.icu_activity_id == icu_activity_id)
        ).one_or_none()
        if row is None:
            return None
        return GivenFeeling(row.icu_activity_id, Feeling(row.value), row.recorded_at)

    def add_feeling(self, athlete_id: UUID, feeling: GivenFeeling) -> None:
        self._c.execute(
            upsert(t.feeling)
            .values(
                athlete_id=athlete_id,
                icu_activity_id=feeling.icu_activity_id,
                value=feeling.value.value,
                recorded_at=feeling.recorded_at,
            )
            .on_conflict_do_nothing()
        )

    def feelings(self, athlete_id: UUID) -> list[tuple[str, Feeling]]:
        f, c = t.feeling, t.run_attachment
        rows = self._c.execute(
            select(f.c.icu_activity_id, f.c.value)
            .join(
                c,
                (c.c.athlete_id == f.c.athlete_id)
                & (c.c.icu_activity_id == f.c.icu_activity_id),
            )
            .where(f.c.athlete_id == athlete_id)
            .order_by(c.c.started_at)
        ).all()
        return [(r.icu_activity_id, Feeling(r.value)) for r in rows]

    def calibration_episodes(self, athlete_id: UUID) -> list[Dated]:
        c = t.calibration_episode
        rows = self._c.execute(
            select(c).where(c.c.athlete_id == athlete_id).order_by(c.c.starts_on)
        ).mappings()
        return [Dated(r["id"], r["starts_on"], r["ends_on"], r["kind"]) for r in rows]

    def add_calibration_episode(
        self, athlete_id: UUID, episode: Dated, at: datetime
    ) -> None:
        self._c.execute(
            insert(t.calibration_episode).values(
                id=episode.id,
                athlete_id=athlete_id,
                starts_on=episode.starts_on,
                ends_on=episode.ends_on,
                kind=episode.kind,
                created_at=at,
            )
        )

    def remove_calibration_episode(self, athlete_id: UUID, episode_id: UUID) -> bool:
        c = t.calibration_episode
        done = self._c.execute(
            delete(c).where(c.c.athlete_id == athlete_id).where(c.c.id == episode_id)
        )
        return done.rowcount > 0

    def overload_episodes(self, athlete_id: UUID) -> list[Episode]:
        e = t.overload_episode
        rows = self._c.execute(
            select(e)
            .where(e.c.athlete_id == athlete_id)
            .order_by(e.c.triggered_on, e.c.created_at)
        ).mappings()
        return [
            Episode(
                id=r["id"],
                triggered_on=r["triggered_on"],
                ended_on=r["ended_on"],
                hard_runs=tuple(r["hard_runs"]),
                measured=tuple(Measured(**m) for m in r["measured"]),
                proposal_id=r["proposal_id"],
            )
            for r in rows
        ]

    def save_overload_episode(
        self,
        athlete_id: UUID,
        episode: Episode,
        parameter_set_id: UUID,
        at: datetime,
    ) -> None:
        values = {
            "ended_on": episode.ended_on,
            "proposal_id": episode.proposal_id,
        }
        self._c.execute(
            upsert(t.overload_episode)
            .values(
                id=episode.id,
                athlete_id=athlete_id,
                triggered_on=episode.triggered_on,
                hard_runs=list(episode.hard_runs),
                measured=[asdict(m) for m in episode.measured],
                parameter_set_id=parameter_set_id,
                created_at=at,
                **values,
            )
            .on_conflict_do_update(
                index_elements=[t.overload_episode.c.id], set_=values
            )
        )

    def set_workout_status(self, workout_id: UUID, status: WorkoutStatus) -> None:
        self._c.execute(
            update(t.workout)
            .where(t.workout.c.id == workout_id)
            .values(status=status.value)
        )

    def erase_trial_state(self, athlete_id: UUID) -> None:
        plans = select(t.plan.c.id).where(t.plan.c.athlete_id == athlete_id)
        workouts = select(t.workout.c.id).where(t.workout.c.plan_id.in_(plans))
        for statement in (
            delete(t.plan_review).where(t.plan_review.c.athlete_id == athlete_id),
            delete(t.overload_episode).where(
                t.overload_episode.c.athlete_id == athlete_id
            ),
            delete(t.proposal).where(t.proposal.c.athlete_id == athlete_id),
            delete(t.run_note).where(t.run_note.c.athlete_id == athlete_id),
            delete(t.feedback).where(t.feedback.c.athlete_id == athlete_id),
            delete(t.compliance).where(t.compliance.c.athlete_id == athlete_id),
            delete(t.feeling).where(t.feeling.c.athlete_id == athlete_id),
            delete(t.run_attachment).where(t.run_attachment.c.athlete_id == athlete_id),
            delete(t.publication_outbox).where(
                t.publication_outbox.c.athlete_id == athlete_id
            ),
            delete(t.step).where(t.step.c.workout_id.in_(workouts)),
            delete(t.workout).where(t.workout.c.plan_id.in_(plans)),
            # replaces_id points inside the same rows: cleared first.
            update(t.plan)
            .where(t.plan.c.athlete_id == athlete_id)
            .values(replaces_id=None, revises_id=None),
            delete(t.plan).where(t.plan.c.athlete_id == athlete_id),
            delete(t.goal).where(t.goal.c.athlete_id == athlete_id),
            delete(t.pace_threshold).where(t.pace_threshold.c.athlete_id == athlete_id),
            delete(t.unavailability).where(t.unavailability.c.athlete_id == athlete_id),
            delete(t.runner_profile).where(t.runner_profile.c.athlete_id == athlete_id),
        ):
            self._c.execute(statement)

    def add_llm_call(self, athlete_id: UUID, call: LlmCallRecord) -> None:
        self._c.execute(
            insert(t.llm_call).values(athlete_id=athlete_id, **asdict(call))
        )

    def llm_calls_since(self, athlete_id: UUID, since: datetime) -> list[LlmCallRecord]:
        c = t.llm_call
        rows = self._c.execute(
            select(
                c.c.usage,
                c.c.model,
                c.c.effort,
                c.c.attempt,
                c.c.input_tokens,
                c.c.output_tokens,
                c.c.cost_eur,
                c.c.duration_s,
                c.c.outcome,
                c.c.job_id,
                c.c.created_at,
            )
            .where(c.c.athlete_id == athlete_id, c.c.created_at >= since)
            .order_by(c.c.created_at)
        ).all()
        return [LlmCallRecord(*row[:6], float(row.cost_eur), *row[7:]) for row in rows]


def _goal(row) -> GoalRecord:
    return GoalRecord(
        row.id,
        Goal(
            row.distance_m,
            row.time_s,
            row.target_on,
            row.max_sessions_per_week,
            tuple(row.secondary),
            row.race,
        ),
        row.created_at,
    )


def _plan_row(plan: PlanRecord) -> dict:
    m = plan.recovery
    return {
        "id": plan.id,
        "goal_id": plan.goal_id,
        "status": plan.status.value,
        "version": plan.version,
        "method": plan.method,
        "method_reason": plan.method_reason,
        "rationale": plan.rationale,
        "pace_threshold_id": plan.pace_threshold_id,
        "parameter_set_id": plan.parameter_set_id,
        "goal_pace_low": plan.goal_pace.low,
        "goal_pace_high": plan.goal_pace.high,
        "realistic_time_s": plan.realistic_time_s,
        "hr_zones": list(plan.hr_zones),
        "instructions": list(plan.instructions),
        "job_id": plan.job_id,
        "step": plan.step,
        "error_code": plan.error_code,
        "error_message": plan.error_message,
        "replaces_id": plan.replaces_id,
        "revises_id": plan.revises_id,
        "revises_digest": plan.revises_digest,
        "recovery_started_on": m.started_on if m else None,
        "last_run_before_break_on": m.last_run_before if m else None,
        "last_normal_week_start": m.last_normal_week_start if m else None,
        "last_normal_week_volume_m": m.last_normal_week_volume_m if m else None,
        "last_normal_week_longest_m": m.last_normal_week_longest_m if m else None,
        "created_at": plan.created_at,
        "proposed_at": plan.proposed_at,
        "activated_at": plan.activated_at,
        "ended_at": plan.ended_at,
    }


def _plan(row) -> PlanRecord:
    return PlanRecord(
        id=row.id,
        goal_id=row.goal_id,
        status=PlanStatus(row.status),
        version=row.version,
        pace_threshold_id=row.pace_threshold_id,
        parameter_set_id=row.parameter_set_id,
        goal_pace=PaceBand(row.goal_pace_low, row.goal_pace_high),
        hr_zones=tuple(row.hr_zones),
        created_at=row.created_at,
        method=row.method,
        method_reason=row.method_reason,
        rationale=row.rationale,
        realistic_time_s=row.realistic_time_s,
        instructions=tuple(row.instructions),
        job_id=row.job_id,
        step=row.step,
        error_code=row.error_code,
        error_message=row.error_message,
        replaces_id=row.replaces_id,
        revises_id=row.revises_id,
        revises_digest=row.revises_digest,
        recovery=Marks(
            row.recovery_started_on,
            row.last_run_before_break_on,
            row.last_normal_week_start,
            row.last_normal_week_volume_m,
            row.last_normal_week_longest_m,
        )
        if row.recovery_started_on is not None
        else None,
        proposed_at=row.proposed_at,
        activated_at=row.activated_at,
        ended_at=row.ended_at,
    )


def _step_rows(workout_id: UUID, blocks: tuple[PlannedBlock, ...]) -> list[dict]:
    rows = []
    seq = 0
    for group, block in enumerate(blocks):
        steps = block.steps if isinstance(block, PlannedRepeat) else (block,)
        for step in steps:
            rows.append(
                {
                    "workout_id": workout_id,
                    "seq": seq,
                    "repeat_group": group if isinstance(block, PlannedRepeat) else None,
                    "repeat_count": block.count
                    if isinstance(block, PlannedRepeat)
                    else None,
                    "kind": step.kind.value,
                    "intensity_ref": step.ref.value,
                    "pace_low": step.pace.low if step.pace else None,
                    "pace_high": step.pace.high if step.pace else None,
                    "hr_low": step.hr.low if step.hr else None,
                    "hr_high": step.hr.high if step.hr else None,
                    "hr_first_zone": step.hr.first_zone if step.hr else None,
                    "hr_last_zone": step.hr.last_zone if step.hr else None,
                    "duration_s": step.duration_s,
                    "distance_m": step.distance_m,
                }
            )
            seq += 1
    return rows


def _blocks(rows) -> tuple[PlannedBlock, ...]:
    out: list[PlannedBlock] = []
    group: list[PlannedStep] = []
    current: tuple[int, int] | None = None
    for r in rows:
        step = PlannedStep(
            kind=StepKind(r.kind),
            ref=IntensityRef(r.intensity_ref),
            pace=PaceBand(r.pace_low, r.pace_high) if r.pace_low is not None else None,
            hr=HrBand(r.hr_low, r.hr_high, r.hr_first_zone, r.hr_last_zone)
            if r.hr_low is not None
            else None,
            duration_s=r.duration_s,
            distance_m=r.distance_m,
        )
        key = (r.repeat_group, r.repeat_count) if r.repeat_group is not None else None
        if current is not None and key != current:
            out.append(PlannedRepeat(current[1], tuple(group)))
            group, current = [], None
        if key is None:
            out.append(step)
        else:
            group.append(step)
            current = key
    if current is not None:
        out.append(PlannedRepeat(current[1], tuple(group)))
    return tuple(out)


def _workout(row, blocks: tuple[PlannedBlock, ...]) -> StoredWorkout:
    return StoredWorkout(
        id=row.id,
        plan_id=row.plan_id,
        day=row.day,
        kind=SessionType(row.kind),
        ref=IntensityRef(row.intensity_ref),
        volume=Volume(row.volume_amount, VolumeUnit(row.volume_unit)),
        purpose=row.purpose,
        justification=row.justification,
        distance_m=row.distance_m,
        duration_s=row.duration_s,
        status=WorkoutStatus(row.status),
        blocks=blocks,
        snapshot=row.snapshot,
    )


def _proposal(row) -> Proposal:
    return Proposal(
        id=row["id"],
        kind=ProposalKind(row["kind"]),
        status=ProposalStatus(row["status"]),
        plan_id=row["plan_id"],
        payload=row["payload"],
        proposed_on=row["proposed_on"],
        created_at=row["created_at"],
        base_plan_version=row["base_plan_version"],
        dismissed_at=row["dismissed_at"],
        decided_at=row["decided_at"],
    )
