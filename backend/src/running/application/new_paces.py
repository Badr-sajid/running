"""New paces proposed (stories 7.8 and 8.5, AD-27, FR23): an estimated threshold,
shown with the paces it changes; « Confirmer » puts it in force and the Séances
from tomorrow on take it, republished; « Refuser » keeps the threshold in force.

It does not expire at midnight: it is checked again at the confirmation (FR19)."""

import uuid
from datetime import date
from uuid import UUID

from running.application.calendar_day import today
from running.application.parameters import current_parameters
from running.application.plans import reresolve
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Tx
from running.application.proposals import Handler, replace_open
from running.domain.pace_threshold import (
    Origin,
    ThresholdStatus,
    ThresholdVersion,
    in_force,
)
from running.domain.plan import PlanStatus
from running.domain.proposal import Effect, Proposal, ProposalKind, ProposalStatus


def pace(s_per_km: int) -> str:
    return f"{s_per_km // 60}:{s_per_km % 60:02d}"


def propose(
    tx: Tx,
    clock: Clock,
    athlete_id: UUID,
    s_per_km: int,
    reason: str,
    origin: Origin,
) -> bool:
    """A new estimate far enough from the threshold in force: an open proposal.
    False when the gap is too small, or nothing is in force."""
    day = today(tx, clock, athlete_id)
    current = in_force(tx.thresholds(athlete_id), day)
    parameter_set_id, p = current_parameters(tx, athlete_id, clock.now())
    if current is None or abs(s_per_km - current.s_per_km) < p.threshold_change_min_s:
        return False
    for v in tx.thresholds(athlete_id):
        # One estimate at a time outside a reprise's own (AD-21).
        if v.status is ThresholdStatus.ESTIMATED and v.origin is not Origin.RECOVERY:
            tx.set_threshold_status(v.id, ThresholdStatus.REJECTED)
    version = ThresholdVersion(
        uuid.uuid7(),
        s_per_km,
        origin,
        ThresholdStatus.ESTIMATED,
        reason,
        day,
        None,
        None,
    )
    tx.add_threshold(athlete_id, version, parameter_set_id, clock.now())
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    replace_open(
        tx,
        athlete_id,
        Proposal(
            id=uuid.uuid7(),
            kind=ProposalKind.PACE_THRESHOLD,
            status=ProposalStatus.OPEN,
            plan_id=active[0].id if active else None,
            payload={"threshold_id": str(version.id)},
            proposed_on=day,
            created_at=clock.now(),
            base_plan_version=active[0].version if active else 0,
        ),
    )
    return True


def _version(tx: Tx, athlete_id: UUID, p: Proposal) -> ThresholdVersion | None:
    wanted = UUID(p.payload["threshold_id"])
    return next((v for v in tx.thresholds(athlete_id) if v.id == wanted), None)


def compute(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID, p: Proposal
) -> Effect | None:
    version = _version(tx, athlete_id, p)
    current = in_force(tx.thresholds(athlete_id), today(tx, clock, athlete_id))
    if version is None or version.status is not ThresholdStatus.ESTIMATED:
        return None
    if current is None or current.s_per_km == version.s_per_km:
        return None
    faster = version.s_per_km < current.s_per_km
    return Effect(
        subject="Nouvelles allures",
        why=f"{version.reason} Seuil d'allure {pace(current.s_per_km)} → "
        f"{pace(version.s_per_km)} /km : tes allures "
        + ("accélèrent" if faster else "ralentissent")
        + " pour les Séances à partir de demain.",
        threshold=(current.s_per_km, version.s_per_km),
        threshold_id=version.id,
    )


def apply(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal, effect: Effect) -> None:
    assert effect.threshold_id is not None
    day: date = today(tx, clock, athlete_id)
    tx.set_threshold_status(
        effect.threshold_id, ThresholdStatus.CONFIRMED, day, clock.now()
    )
    confirmed = _version(tx, athlete_id, p)
    assert confirmed is not None
    reresolve(tx, clock, athlete_id, confirmed)


def on_refuse(tx: Tx, athlete_id: UUID, effect: Effect) -> None:
    """« Refuser » keeps the threshold in force; the estimate is rejected."""
    if effect.threshold_id is not None:
        tx.set_threshold_status(effect.threshold_id, ThresholdStatus.REJECTED)


HANDLER = Handler(compute=compute, apply=apply, on_refuse=on_refuse)
