"""« Revoir le plan » (stories 7.3, 7.4, FR18): a new version of the rest of the
current Plan, generated like a Plan and reviewed like one. Accepted, its Séances
replace the coming ones of the same Plan, which goes on.

A revision is a Plan record whose `revises_id` names the current Plan. The digest of
the current Plan's coming Séances is kept with it: an Imprévu, an Ajustement or a
modification since its generation makes it no longer up to date (FR6)."""

import hashlib
import json
from dataclasses import replace
from datetime import date, datetime
from uuid import UUID

from running.application import plans
from running.application.calendar_day import local_day, today
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.store import Store, Tx
from running.application.proposals import obsolete_for_plan
from running.domain.pace_threshold import ThresholdStatus
from running.domain.plan import PlanRecord, PlanStatus, StoredWorkout, WorkoutStatus

PENDING = frozenset({PlanStatus.GENERATING, PlanStatus.PROPOSED})
DAY_NAMES = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def digest(workouts: list[StoredWorkout], after: date) -> str:
    """The coming Séances as the revision saw them. Done or manquée since does not
    count: only what the athlete or an Imprévu changed (AD-21)."""
    seen = sorted(
        (
            str(w.id),
            w.day.isoformat(),
            w.kind.value,
            w.distance_m,
            w.status is WorkoutStatus.CANCELLED,
        )
        for w in workouts
        if w.day > after
    )
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()


def current(tx: Tx, athlete_id: UUID) -> PlanRecord | None:
    found = tx.plans(athlete_id, plans.CURRENT)
    return found[0] if found else None


def pending(tx: Tx, athlete_id: UUID, plan_id: UUID) -> PlanRecord | None:
    """The revision being generated or waiting to be read; a failed one until
    « Revenir au plan »."""
    newest = tx.plans(
        athlete_id, frozenset({*PENDING, PlanStatus.FAILED})
    )  # newest first
    mine = [p for p in newest if p.revises_id == plan_id]
    return mine[0] if mine else None


def request(
    store: Store, facts: DecisionFacts, jobs: Jobs, clock: Clock, athlete_id: UUID
) -> PlanRecord:
    """« Revoir le plan », or « Reprendre » a Plan in pause (story 7.5): one
    already waiting is opened again, without the LLM."""
    with store.transaction() as tx:
        plan = current(tx, athlete_id)
        if plan is None:
            raise plans.PlanError("PLAN_NOT_ACTIVE", "Aucun Plan en cours.")
        waiting = pending(tx, athlete_id, plan.id)
        if waiting is not None and waiting.status in PENDING:
            return waiting
    return plans.request_generation(
        store,
        facts,
        jobs,
        clock,
        athlete_id,
        plan.goal_id,
        revises_id=plan.id,
    )


def said(day: date) -> str:
    return f"{DAY_NAMES[day.weekday()]} {day.day}"


def not_kept(tx: Tx, revision: PlanRecord) -> list[str]:
    """The Séances the athlete changed that the revision does not keep (FR19)."""
    if revision.revises_id is None:
        return []
    proposed = [
        w for w in tx.workouts(revision.id) if w.status is WorkoutStatus.PLANNED
    ]
    if not proposed:
        return []
    first = min(w.day for w in proposed)
    return [
        f"{w.snapshot.get('name', '')} du {said(w.day)}"
        for w in sorted(tx.workouts(revision.revises_id), key=lambda w: w.day)
        if w.status is WorkoutStatus.PLANNED
        and w.day >= first
        and int(w.snapshot.get("athlete_edits", 0)) > 0
    ]


def staleness(tx: Tx, athlete_id: UUID, revision: PlanRecord) -> plans.Staleness | None:
    """Changed since its generation: an Imprévu, an Ajustement or a modification."""
    assert revision.revises_id is not None
    plan = tx.plan(revision.revises_id)
    if plan is None or plan.status not in plans.CURRENT:
        return plans.Staleness(
            "PLAN_CHANGED",
            "Ton Plan n'est plus en cours : cette révision ne tient plus.",
        )
    asked_on = local_day(tx, athlete_id, revision.created_at)
    seen = digest(tx.workouts(plan.id), asked_on)
    if seen != revision.revises_digest:
        return plans.Staleness(
            "PLAN_CHANGED",
            "Ton Plan a changé depuis cette révision (Imprévu, Ajustement ou "
            "modification) : elle n'est plus à jour.",
        )
    return None


def apply(
    tx: Tx, clock: Clock, athlete_id: UUID, revision: PlanRecord, now: datetime
) -> PlanRecord:
    """The same Plan goes on: its coming Séances are replaced, not counted, and the
    publication follows (FR18). A Plan in pause is active again (story 7.5)."""
    assert revision.revises_id is not None
    plan = tx.plan(revision.revises_id, for_update=True)
    assert plan is not None
    proposed = [
        w for w in tx.workouts(revision.id) if w.status is WorkoutStatus.PLANNED
    ]
    first = min((w.day for w in proposed), default=today(tx, clock, athlete_id))
    replaced = [
        replace(
            w,
            status=WorkoutStatus.CANCELLED,
            snapshot={**w.snapshot, "cancel_reason": "revised"},
        )
        for w in tx.workouts(plan.id)
        if w.status is WorkoutStatus.PLANNED and w.day >= first
    ]
    tx.save_workouts(plan.id, replaced)
    for w in replaced:
        tx.enqueue_publication(athlete_id, w.id, "delete", now)
    moved = [replace(w, plan_id=plan.id) for w in proposed]
    tx.save_workouts(plan.id, moved)
    for w in moved:
        tx.enqueue_publication(athlete_id, w.id, "upsert", now)
    obsolete_for_plan(tx, athlete_id, plan.id)
    # Counted apart from the Ajustements (SM-C1): an accepted revision keeps its
    # record, activated and ended at once.
    tx.save_plan(
        replace(revision, status=PlanStatus.REPLACED, activated_at=now, ended_at=now)
    )
    went_on = replace(
        plan,
        status=PlanStatus.ACTIVE,
        version=plan.version + 1,
        pace_threshold_id=revision.pace_threshold_id,
        parameter_set_id=revision.parameter_set_id,
        goal_pace=revision.goal_pace,
        hr_zones=revision.hr_zones,
        method=revision.method,
        method_reason=revision.method_reason,
        rationale=revision.rationale,
        recovery=revision.recovery,
    )
    plans.settle_recovery(tx, athlete_id, revision, ThresholdStatus.CONFIRMED, clock)
    tx.save_plan(went_on)
    return went_on


def drop(tx: Tx, clock: Clock, athlete_id: UUID, plan_id: UUID) -> None:
    """Its Plan stopped or ended: a revision waiting to be read goes with it. One
    being generated is dropped when its generation ends."""
    for r in tx.plans(athlete_id, frozenset({PlanStatus.PROPOSED})):
        if r.revises_id == plan_id:
            tx.save_plan(replace(r, status=PlanStatus.ABANDONED, ended_at=clock.now()))
            plans.settle_recovery(tx, athlete_id, r, ThresholdStatus.REJECTED, clock)


def back_to_plan(store: Store, athlete_id: UUID, revision_id: UUID, now) -> None:
    """« Revenir au plan » after a failed revision: the current Plan is unchanged."""
    with store.transaction() as tx:
        revision = tx.plan(revision_id, for_update=True)
        if (
            revision is None
            or revision.revises_id is None
            or revision.status is not PlanStatus.FAILED
        ):
            raise plans.PlanError("PLAN_NOT_FOUND")
        tx.save_plan(replace(revision, status=PlanStatus.ABANDONED, ended_at=now))


def applied(tx: Tx, athlete_id: UUID, plan_id: UUID) -> int:
    """How many revisions changed this Plan (SM-C1)."""
    return sum(
        1
        for p in tx.plans(athlete_id, frozenset({PlanStatus.REPLACED}))
        if p.revises_id == plan_id and p.activated_at is not None
    )
