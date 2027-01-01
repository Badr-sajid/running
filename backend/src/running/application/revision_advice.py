"""The advice to revise the Plan (story 7.9, AD-30, FR18): once per episode.

After each sync: 14 days without a run, half of the Séances missed over 14 days
(3 planned at least), or 3 Séances not respected in a row open the sheet, with
its reason in figures. « Fermer » closes it for the episode; when every signal is
back to normal, a new signal opens a new episode. Nothing here changes the Plan nor
calls the LLM: « Revoir le plan » starts a revision (story 7.3)."""

import uuid
from dataclasses import replace
from datetime import date, timedelta
from uuid import UUID

from running.application import plans, revision
from running.application.calendar_day import local_day, today
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.store import Store, Tx
from running.application.proposals import Handler
from running.domain.plan import PlanRecord, PlanStatus, WorkoutStatus
from running.domain.proposal import Effect, Proposal, ProposalKind, ProposalStatus
from running.domain.session import SessionType

WINDOW_DAYS = 14
MIN_PLANNED = 3
STREAK = 3


def _since(tx: Tx, athlete_id: UUID, plan: PlanRecord) -> date:
    """Facts from before the Plan, or before its last revision, do not count."""
    starts = [plan.activated_at or plan.created_at] + [
        r.activated_at
        for r in tx.plans(athlete_id, frozenset({PlanStatus.REPLACED}))
        if r.revises_id == plan.id and r.activated_at is not None
    ]
    return local_day(tx, athlete_id, max(starts))


def signal(tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID) -> str | None:
    """The reason in figures, or None when every signal is normal."""
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    if not active:
        return None
    plan = active[0]
    day = today(tx, clock, athlete_id)
    workouts = tx.workouts(plan.id)
    if plans._awaiting_race(workouts, day):
        return None
    since = _since(tx, athlete_id, plan)
    runs = [r.day for r in plans._done(facts, day)]
    last = max(runs, default=None)
    if (day - since).days >= WINDOW_DAYS and (
        last is None or (day - last).days >= WINDOW_DAYS
    ):
        gap = (day - last).days if last else (day - since).days
        return f"{gap} jours sans Course : ton Plan ne colle plus à ce que tu fais."
    past = sorted(
        (
            w
            for w in workouts
            if w.status is not WorkoutStatus.CANCELLED
            and w.kind is not SessionType.RACE
            and since <= w.day < day
        ),
        key=lambda w: w.day,
    )
    recent = [w for w in past if w.day >= day - timedelta(days=WINDOW_DAYS)]
    missed = [w for w in recent if w.status is WorkoutStatus.MISSED]
    if len(recent) >= MIN_PLANNED and len(missed) * 2 >= len(recent):
        return (
            f"{len(missed)} Séances manquées sur {len(recent)} prévues ces "
            f"{WINDOW_DAYS} derniers jours."
        )
    respected = {
        c.workout_id: c.result.respected
        for c in tx.compliances(athlete_id)
        if c.workout_id is not None
    }
    streak = past[-STREAK:]
    if len(streak) == STREAK and all(
        w.status is WorkoutStatus.MISSED or respected.get(w.id) is False for w in streak
    ):
        return f"{STREAK} Séances non respectées d'affilée."
    return None


def _latest(tx: Tx, athlete_id: UUID, plan_id: UUID) -> Proposal | None:
    mine = [
        p
        for p in tx.proposals(athlete_id, open_only=False)
        if p.kind is ProposalKind.PLAN_REVISION and p.plan_id == plan_id
    ]
    return max(mine, key=lambda p: p.created_at) if mine else None


def review(store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID) -> None:
    """After each sync: opens an episode, or ends it once the signals are normal."""
    with store.transaction() as tx:
        active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
        if not active:
            return
        plan = active[0]
        reason = signal(tx, facts, clock, athlete_id)
        latest = _latest(tx, athlete_id, plan.id)
        if reason is None:
            if latest is not None and not latest.payload.get("ended"):
                status = (
                    ProposalStatus.OBSOLETE
                    if latest.status is ProposalStatus.OPEN
                    else latest.status
                )
                tx.save_proposal(
                    athlete_id,
                    replace(
                        latest, status=status, payload={**latest.payload, "ended": True}
                    ),
                )
            return
        if latest is not None and not latest.payload.get("ended"):
            return  # the same episode: shown once
        tx.save_proposal(
            athlete_id,
            Proposal(
                id=uuid.uuid7(),
                kind=ProposalKind.PLAN_REVISION,
                status=ProposalStatus.OPEN,
                plan_id=plan.id,
                payload={"reason": reason},
                proposed_on=today(tx, clock, athlete_id),
                created_at=clock.now(),
                base_plan_version=plan.version,
            ),
        )


def compute(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID, p: Proposal
) -> Effect | None:
    plan = tx.plan(p.plan_id) if p.plan_id else None
    if plan is None or plan.status is not PlanStatus.ACTIVE:
        return None
    return Effect(subject="Revoir ton Plan ?", why=p.payload["reason"])


def apply(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal, effect: Effect) -> None:
    """Nothing to write: « Revoir le plan » goes through `start`."""


HANDLER = Handler(compute=compute, apply=apply)


def start(
    store: Store,
    facts: DecisionFacts,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    proposal_id: UUID,
) -> PlanRecord:
    """« Revoir le plan »: a revision starts; refused (story 7.7 among others), the
    advice stays open."""
    with store.transaction() as tx:
        p = tx.proposal(proposal_id)
        if p is None or p.kind is not ProposalKind.PLAN_REVISION:
            raise plans.PlanError("PROPOSAL_NOT_FOUND")
    started = revision.request(store, facts, jobs, clock, athlete_id)
    with store.transaction() as tx:
        tx.save_proposal(
            athlete_id,
            replace(p, status=ProposalStatus.CONFIRMED, decided_at=clock.now()),
        )
    return started
