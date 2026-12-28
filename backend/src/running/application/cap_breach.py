"""« Plafond dépassé » (story 6.6, FR18, FR19): one proposal brings back to the cap
every Séance to come that passes it, never the Épreuve, without a regeneration.

Opened after a sync when a Séance of the next 7 days passes the cap. Refused, its
Séances keep their ⚠️ and never enter a new proposal. Once every Séance fits again
it is no longer to confirm. An Imprévu that causes a passing carries the
reductions in its own proposal.
"""

import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from uuid import UUID

from running.application import adjust
from running.application.calendar_day import today
from running.application.feelings import hidden
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store, Tx
from running.application.proposals import Handler, replace_open
from running.domain.cap_warning import Reference, Upcoming, cap_warnings, caps
from running.domain.parameters import Parameters
from running.domain.plan import PlanRecord, PlanStatus, StoredWorkout, WorkoutStatus
from running.domain.proposal import (
    Change,
    Effect,
    Proposal,
    ProposalKind,
    ProposalStatus,
)

REFUSED = "cap_refused"  # on a Séance: its reduction was refused, for good


@dataclass(frozen=True)
class State:
    plan: PlanRecord
    today: date
    p: Parameters
    done: list[Reference]
    workouts: dict[UUID, StoredWorkout]  # the Séances to come

    def upcoming(self, changes: tuple[Change, ...] = ()) -> list[Upcoming]:
        """The Séances to come, after `changes` if given."""
        by_id = {c.workout_id: c for c in changes}
        out = []
        for w in self.workouts.values():
            c = by_id.get(w.id)
            if c is not None and c.cancelled:
                continue
            day = c.after_day if c and c.after_day else w.day
            metres = c.after_distance_m if c and c.after_distance_m else w.distance_m
            out.append(Upcoming(w.id, day, w.kind, metres))
        return out

    @property
    def kept(self) -> frozenset[UUID]:
        return frozenset(
            w.id for w in self.workouts.values() if w.snapshot.get(REFUSED)
        )


def state(tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID) -> State | None:
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    if not active:
        return None
    plan = active[0]
    day = today(tx, clock, athlete_id)
    p = tx.parameters(plan.parameter_set_id)
    assert p is not None
    waiting = hidden(tx, athlete_id).activity_ids
    races = {
        a.icu_activity_id
        for a in tx.attachments(athlete_id)
        if a.workout_id is not None
        and (w := tx.workout(a.workout_id)) is not None
        and w.kind.value == "race"
    }
    since = day - timedelta(days=p.run_cap_window_days)
    done = [
        Reference(r.started_at.date(), r.distance_m, r.icu_activity_id in waiting)
        for r in facts.received_runs(datetime.combine(since, time()))
        if r.icu_activity_id not in races
    ]
    workouts = {
        w.id: w
        for w in tx.workouts(plan.id)
        if w.status is WorkoutStatus.PLANNED and w.day >= day
    }
    return State(plan, day, p, done, workouts)


def _reductions(
    tx: Tx, athlete_id: UUID, s: State, changes: tuple[Change, ...] = ()
) -> list[Change]:
    found = caps(s.done, s.upcoming(changes), s.today, s.p, s.kept)
    touched = {c.workout_id for c in changes}
    return [
        adjust.shrink_change(tx, athlete_id, s.workouts[i], cap)
        for i, cap in sorted(found.items(), key=lambda x: s.workouts[x[0]].day)
        if i not in touched
    ]


def caused(
    tx: Tx,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    changes: tuple[Change, ...],
) -> tuple[Change, ...]:
    """The reductions an Imprévu causes (FR19): over the cap after its changes,
    not before."""
    s = state(tx, facts, clock, athlete_id)
    if s is None:
        return ()
    before = {c.workout_id for c in _reductions(tx, athlete_id, s)}
    return tuple(
        c for c in _reductions(tx, athlete_id, s, changes) if c.workout_id not in before
    )


def _breaching(s: State) -> bool:
    """A Séance of the next days passes the cap, its reduction not refused."""
    warned = cap_warnings(s.done, s.upcoming(), s.today, s.p)
    return any(i not in s.kept for i in warned)


def compute(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID, p: Proposal
) -> Effect | None:
    s = state(tx, facts, clock, athlete_id)
    if s is None or not _breaching(s):
        return None  # the cap holds again: nothing to confirm
    changes = tuple(_reductions(tx, athlete_id, s))
    if not changes:
        return None
    many = len(changes) > 1
    return Effect(
        subject="Plafond dépassé",
        why=(
            f"Après une sortie manquée, {len(changes)} Séance"
            + ("s passent" if many else " passe")
            + f" {s.p.run_cap_pct} % de ta plus longue course des "
            f"{s.p.run_cap_window_days} jours d'avant. Je "
            + ("les ramène" if many else "la ramène")
            + " au plafond, sans toucher au reste du Plan."
        ),
        changes=changes,
    )


def apply(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal, effect: Effect) -> None:
    adjust.apply_changes(tx, clock, athlete_id, effect.changes)


def on_refuse(tx: Tx, athlete_id: UUID, effect: Effect) -> None:
    """Refused for good: these Séances keep ⚠️ and their gap (FR18)."""
    for c in effect.changes:
        w = tx.workout(c.workout_id)
        if w is not None:
            tx.save_workouts(
                w.plan_id, [replace(w, snapshot={**w.snapshot, REFUSED: True})]
            )


HANDLER = Handler(compute=compute, apply=apply, on_refuse=on_refuse)


def review(store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID) -> bool:
    """After a sync: opens the proposal if a Séance of the next days passes the cap
    and none is open. True if one was opened."""
    with store.transaction() as tx:
        if any(p.kind is ProposalKind.CAP_BREACH for p in tx.proposals(athlete_id)):
            return False
        s = state(tx, facts, clock, athlete_id)
        if s is None or not _breaching(s):
            return False
        proposal = Proposal(
            id=uuid.uuid7(),
            kind=ProposalKind.CAP_BREACH,
            status=ProposalStatus.OPEN,
            plan_id=s.plan.id,
            payload={},
            proposed_on=s.today,
            created_at=clock.now(),
            base_plan_version=s.plan.version,
        )
        if compute(tx, facts, clock, athlete_id, proposal) is None:
            return False
        replace_open(tx, athlete_id, proposal)
    return True
