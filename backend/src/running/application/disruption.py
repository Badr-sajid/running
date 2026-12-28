"""An Imprévu (FR17, FR19): « Empêchement › Dernière minute » (story 6.3).

The athlete answers one question, cancel or move; the app proposes, with its why
and the Séances touched, before and after. Nothing changes before « Confirmer ».
The Épreuve is never proposed: it goes with its Plan only.
"""

import uuid
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from running.application import edit_workout
from running.application.calendar_day import today
from running.application.plans import PlanError, _done, cancellable
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store, Tx
from running.application.proposals import Handler, replace_open
from running.domain.plan import PlanStatus, StoredWorkout, WorkoutStatus
from running.domain.proposal import (
    Change,
    Effect,
    Proposal,
    ProposalKind,
    ProposalStatus,
)
from running.domain.session import SessionType

DAY_NAMES = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOVE_WITHIN_DAYS = 7
Choice = Literal["cancel", "move"]


def said(day: date) -> str:
    return f"{DAY_NAMES[day.weekday()]} {day.day}"


def _name(w: StoredWorkout) -> str:
    return str(w.snapshot.get("name", ""))


@dataclass(frozen=True)
class Target:
    """The Séance « Dernière minute » is about, or why there is none."""

    workout: StoredWorkout | None
    none_reason: str | None = None


def _next_seance(tx: Tx, clock: Clock, athlete_id: UUID) -> Target:
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    if not active:
        return Target(None, "Aucun Plan en cours.")
    day = today(tx, clock, athlete_id)
    coming = sorted(
        (
            w
            for w in tx.workouts(active[0].id)
            if w.status is WorkoutStatus.PLANNED and w.day >= day
        ),
        key=lambda w: w.day,
    )
    if not coming:
        return Target(None, "Plus aucune Séance à venir.")
    first = coming[0]
    if first.kind is SessionType.RACE:
        return Target(None, "Ta prochaine Séance est ton Épreuve : rien n'est proposé.")
    if not cancellable(tx, clock, athlete_id, first):
        return Target(None, "Ta Séance du jour a déjà sa Course.")
    return Target(first)


def last_minute_target(store: Store, clock: Clock, athlete_id: UUID) -> Target:
    with store.transaction() as tx:
        return _next_seance(tx, clock, athlete_id)


def _move_day(c: edit_workout.Context, done) -> tuple[date, edit_workout.Judged] | None:
    """The first free day within a week that keeps every safety cap, preferably
    one of the athlete's days."""
    fallback = None
    for n in range(1, MOVE_WITHIN_DAYS + 1):
        day = max(c.today, c.workout.day) + timedelta(days=n)
        if edit_workout._greyed(c, day) is not None:
            continue
        judged = edit_workout.judge(c, done, replace(c.workout, day=day))
        if judged.blocking:
            continue
        if not judged.infos and not judged.warnings:
            return day, judged
        fallback = fallback or (day, judged)
    return fallback


def compute(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID, p: Proposal
) -> Effect | None:
    workout_id = UUID(p.payload["workout_id"])
    try:
        c, races = edit_workout._context(tx, clock, athlete_id, workout_id)
    except PlanError:
        return None  # done, cancelled or gone since: moot
    w = c.workout
    subject = f"{_name(w)} du {said(w.day)}"
    if p.payload["choice"] == "cancel":
        return Effect(
            subject=subject,
            why="Empêchement de dernière minute : la Séance est annulée et retirée "
            "de ta montre. Le reste du Plan ne bouge pas.",
            changes=(
                Change(w.id, _name(w), w.day, w.distance_m, cancel_reason="disruption"),
            ),
        )
    found = _move_day(c, _done(facts, c.today, races))
    if found is None:
        return Effect(
            subject=subject,
            why="Aucun jour libre dans la semaine ne garde tes garde-fous : "
            "annule-la plutôt.",
        )
    day, judged = found
    notes = " ".join(judged.warnings + judged.infos)
    return Effect(
        subject=subject,
        why=f"Empêchement de dernière minute : la Séance passe au {said(day)}, "
        "premier jour libre qui garde tes garde-fous." + (f" {notes}" if notes else ""),
        changes=(
            Change(
                w.id,
                _name(w),
                w.day,
                w.distance_m,
                after_name=_name(w),
                after_day=day,
                after_distance_m=w.distance_m,
            ),
        ),
    )


def apply(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal, effect: Effect) -> None:
    now = clock.now()
    for change in effect.changes:
        w = tx.workout(change.workout_id)
        assert w is not None
        if change.cancelled:
            reason = change.cancel_reason or "disruption"
            tx.save_workouts(
                w.plan_id,
                [
                    replace(
                        w,
                        status=WorkoutStatus.CANCELLED,
                        snapshot={**w.snapshot, "cancel_reason": reason},
                    )
                ],
            )
            tx.enqueue_publication(athlete_id, w.id, "delete", now)
        else:
            assert change.after_day is not None
            moved = replace(w, day=change.after_day)
            if change.after_distance_m is not None:
                moved = replace(moved, distance_m=change.after_distance_m)
            tx.save_workouts(w.plan_id, [moved])
            tx.enqueue_publication(athlete_id, w.id, "upsert", now)


HANDLER = Handler(compute=compute, apply=apply)


def propose_last_minute(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID, choice: Choice
) -> tuple[Proposal, Effect]:
    """The answer to « Annuler ou déplacer ? »: a proposal, nothing changed yet."""
    with store.transaction() as tx:
        target = _next_seance(tx, clock, athlete_id)
        if target.workout is None:
            raise PlanError("NOTHING_TO_PROPOSE", target.none_reason or "")
        plan = tx.plan(target.workout.plan_id)
        assert plan is not None
        proposal = Proposal(
            id=uuid.uuid7(),
            kind=ProposalKind.DISRUPTION,
            status=ProposalStatus.OPEN,
            plan_id=plan.id,
            payload={
                "reason": "last_minute",
                "choice": choice,
                "workout_id": str(target.workout.id),
            },
            proposed_on=today(tx, clock, athlete_id),
            created_at=clock.now(),
            base_plan_version=plan.version,
        )
        effect = compute(tx, facts, clock, athlete_id, proposal)
        assert effect is not None
        replace_open(tx, athlete_id, proposal)
    return proposal, effect
