"""advance_calendar (FR7, FR18, AD-21): what the passing of time alone changes.

Run in each successful sync, after the attachment (AD-6): a failed sync changes
nothing, so no Séance becomes manquée on a day whose runs were not received (AR25).
Idempotent: run twice, it gives the same result."""

from dataclasses import replace
from datetime import timedelta
from uuid import UUID

from running.application import revision
from running.application.calendar_day import today
from running.application.ports.clock import Clock
from running.application.ports.store import Store, Tx
from running.application.proposals import expire_due, obsolete_for_plan
from running.domain.plan import PlanStatus, WorkoutStatus
from running.domain.session import SessionType

# An Épreuve without its run yet: the Plan waits for it, 3 days at most (AD-21).
RACE_WAIT_DAYS = 3


def advance_calendar(store: Store, clock: Clock, athlete_id: UUID) -> int:
    """Returns how many Séances and Plans changed."""
    changed = 0
    with store.transaction() as tx:
        changed += expire_due(tx, clock, athlete_id)  # FR19: with their day
    with store.transaction() as tx:
        changed += _expire_suspended(tx, clock, athlete_id)
    with store.transaction() as tx:
        active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        if not active:
            return changed
        plan = active[0]
        day = today(tx, clock, athlete_id)
        workouts = tx.workouts(plan.id)
        missed = [
            replace(w, status=WorkoutStatus.MISSED)
            for w in workouts
            if w.status is WorkoutStatus.PLANNED
            and w.day < day
            and w.kind is not SessionType.RACE
        ]
        if missed:
            tx.save_workouts(plan.id, missed)
            changed += len(missed)
        if workouts and _finished(workouts, day):
            # 3 days without its run: the Épreuve is manquée (story 5.3).
            unrun = [
                replace(w, status=WorkoutStatus.MISSED)
                for w in workouts
                if w.kind is SessionType.RACE and w.status is WorkoutStatus.PLANNED
            ]
            if unrun:
                tx.save_workouts(plan.id, unrun)
                changed += len(unrun)
            tx.save_plan(
                replace(plan, status=PlanStatus.FINISHED, ended_at=clock.now())
            )
            obsolete_for_plan(tx, athlete_id, plan.id)
            revision.drop(tx, clock, athlete_id, plan.id)
            # The Bilan (AD-24) is asked for here from epic 5.
            changed += 1
    return changed


def _finished(workouts, day) -> bool:
    last = max(w.day for w in workouts)
    if day <= last:
        return False
    races = [
        w
        for w in workouts
        if w.kind is SessionType.RACE and w.status is WorkoutStatus.PLANNED
    ]
    # Waiting for the race's run: never more than 3 days after its day.
    return all(day > w.day + timedelta(days=RACE_WAIT_DAYS) for w in races)


def _expire_suspended(tx: Tx, clock: Clock, athlete_id: UUID) -> int:
    """A Plan in pause past the date of its Objectif is cancelled; its Bilan can
    be read, and the Accueil says why (story 7.2, FR7)."""
    suspended = tx.plans(athlete_id, frozenset({PlanStatus.SUSPENDED}), for_update=True)
    if not suspended:
        return 0
    plan = suspended[0]
    goal = tx.goal(plan.goal_id)
    assert goal is not None
    if today(tx, clock, athlete_id) <= goal.goal.target_day:
        return 0
    tx.save_plan(replace(plan, status=PlanStatus.CANCELLED, ended_at=clock.now()))
    obsolete_for_plan(tx, athlete_id, plan.id)
    revision.drop(tx, clock, athlete_id, plan.id)
    return 1
