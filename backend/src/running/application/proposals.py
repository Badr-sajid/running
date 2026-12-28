"""The life of a proposal (AD-4, AD-18): shown, put off, refused or confirmed.

Each kind computes its effect on the current state with one function, for the
display as for the confirmation: the effect is never replayed. A confirmation whose
effect changed since it was shown applies nothing (PROPOSAL_STALE): the front reads
it again and shows the new one first.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from uuid import UUID

from running.application.calendar_day import today
from running.application.plans import PlanError
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.store import Store, Tx
from running.domain.plan import PlanStatus
from running.domain.proposal import (
    Effect,
    Proposal,
    ProposalKind,
    ProposalStatus,
    ordered,
)

# (tx, facts, clock, athlete, proposal) -> the effect now, None once moot.
Compute = Callable[[Tx, DecisionFacts, Clock, UUID, Proposal], Effect | None]
# (tx, clock, athlete, proposal, effect): writes it, with its outbox rows.
Apply = Callable[[Tx, Clock, UUID, Proposal, Effect], None]
# (tx, athlete, effect): what a refusal keeps (story 6.6).
Refused = Callable[[Tx, UUID, Effect], None]


@dataclass(frozen=True)
class Handler:
    compute: Compute
    apply: Apply
    on_refuse: Refused | None = None


def _handlers() -> dict[ProposalKind, Handler]:
    from running.application import (
        ai_edit,
        cap_breach,
        disruption,
        new_paces,
        overload,
        revision_advice,
    )

    return {
        ProposalKind.DISRUPTION: disruption.HANDLER,
        ProposalKind.CAP_BREACH: cap_breach.HANDLER,
        ProposalKind.AI_EDIT: ai_edit.HANDLER,
        ProposalKind.PACE_THRESHOLD: new_paces.HANDLER,
        ProposalKind.PLAN_REVISION: revision_advice.HANDLER,
        ProposalKind.OVERLOAD: overload.HANDLER,
    }


def replace_open(tx: Tx, athlete_id: UUID, proposal: Proposal) -> None:
    """A new proposal replaces the open one of its kind (AD-21)."""
    for old in tx.proposals(athlete_id):
        if old.kind is proposal.kind:
            tx.save_proposal(athlete_id, replace(old, status=ProposalStatus.REPLACED))
    tx.save_proposal(athlete_id, proposal)


def obsolete_for_plan(tx: Tx, athlete_id: UUID, plan_id: UUID) -> None:
    """Its Plan stopped or ended: the proposals on it are moot (AD-21)."""
    for p in tx.proposals(athlete_id):
        if p.plan_id == plan_id:
            tx.save_proposal(athlete_id, replace(p, status=ProposalStatus.OBSOLETE))


def expire_due(tx: Tx, clock: Clock, athlete_id: UUID) -> int:
    """The daily ones end with their day (FR19): run by advance_calendar."""
    day = today(tx, clock, athlete_id)
    due = [p for p in tx.proposals(athlete_id) if p.expired(day)]
    for p in due:
        tx.save_proposal(
            athlete_id,
            replace(p, status=ProposalStatus.EXPIRED, decided_at=clock.now()),
        )
    return len(due)


@dataclass(frozen=True)
class Shown:
    proposal: Proposal
    effect: Effect

    @property
    def auto_open(self) -> bool:
        return self.proposal.dismissed_at is None


def pending(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> list[Shown]:
    """The open proposals, in their order, each with its effect now (AD-18)."""
    handlers = _handlers()
    out = []
    with store.transaction() as tx:
        day = today(tx, clock, athlete_id)
        for p in ordered(tx.proposals(athlete_id)):
            if p.expired(day) or p.kind not in handlers:
                continue
            effect = handlers[p.kind].compute(tx, facts, clock, athlete_id, p)
            if effect is not None:
                out.append(Shown(p, effect))
    return out


def _open(tx: Tx, clock: Clock, athlete_id: UUID, proposal_id: UUID) -> Proposal:
    p = tx.proposal(proposal_id)
    if p is None:
        raise PlanError("PROPOSAL_NOT_FOUND", "Proposition introuvable.")
    if p.status is not ProposalStatus.OPEN:
        raise PlanError("PROPOSAL_CLOSED", "Cette proposition est déjà tranchée.")
    if p.expired(today(tx, clock, athlete_id)):
        tx.save_proposal(
            athlete_id,
            replace(p, status=ProposalStatus.EXPIRED, decided_at=clock.now()),
        )
        raise PlanError(
            "PROPOSAL_EXPIRED",
            "Trop tard : cette proposition a pris fin à minuit. Ton Plan n'a pas "
            "changé.",
        )
    return p


def later(store: Store, clock: Clock, athlete_id: UUID, proposal_id: UUID) -> None:
    """« Décider plus tard »: still open, but it no longer opens by itself."""
    with store.transaction() as tx:
        p = _open(tx, clock, athlete_id, proposal_id)
        tx.save_proposal(athlete_id, replace(p, dismissed_at=clock.now()))


def refuse(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    proposal_id: UUID,
) -> None:
    """« Refuser »: the Plan stays as it is."""
    with store.transaction() as tx:
        p = _open(tx, clock, athlete_id, proposal_id)
        handler = _handlers().get(p.kind)
        if handler is not None and handler.on_refuse is not None:
            effect = handler.compute(tx, facts, clock, athlete_id, p)
            if effect is not None:
                handler.on_refuse(tx, athlete_id, effect)
        tx.save_proposal(
            athlete_id,
            replace(p, status=ProposalStatus.REFUSED, decided_at=clock.now()),
        )


def confirm(
    store: Store,
    facts: DecisionFacts,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    proposal_id: UUID,
    digest: str,
) -> Effect:
    """« Confirmer »: recomputed under the Plan lock, applied only if it is still
    the effect that was shown; then republished."""
    handler_of = _handlers()
    with store.transaction() as tx:
        tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        p = _open(tx, clock, athlete_id, proposal_id)
        handler = handler_of[p.kind]
        effect = handler.compute(tx, facts, clock, athlete_id, p)
        if effect is None:
            tx.save_proposal(athlete_id, replace(p, status=ProposalStatus.OBSOLETE))
            raise PlanError(
                "PROPOSAL_STALE",
                "Une Séance visée a changé depuis : refais ta demande. Ton Plan n'a "
                "pas changé."
                if p.kind is ProposalKind.AI_EDIT
                else "Ton Plan a changé : cette proposition ne tient plus.",
            )
        if effect.digest != digest:
            raise PlanError(
                "PROPOSAL_STALE",
                "Ton Plan a changé depuis : relis la proposition mise à jour.",
            )
        handler.apply(tx, clock, athlete_id, p, effect)
        tx.save_proposal(
            athlete_id,
            replace(p, status=ProposalStatus.CONFIRMED, decided_at=clock.now()),
        )
    jobs.request_publication(athlete_id)
    return effect
