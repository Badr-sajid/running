"""Paces kept up to date (story 8.5, AD-27, FR23): after each sync, the Seuil
d'allure is estimated again on a new best effort of the 16 weeks, or when nothing
was estimated for the review period, up or down. A gap under the minimum proposes
nothing; it is kept as a rejected estimate, so the next one waits for a new best
effort or the next review. Nothing during the Mode Reprise or a reprise waiting.
"""

import uuid
from datetime import date, timedelta
from uuid import UUID

from running.application import new_paces
from running.application.calendar_day import today
from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store, Tx
from running.application.threshold import _efforts
from running.domain.pace_threshold import (
    Effort,
    Estimate,
    Origin,
    ThresholdStatus,
    ThresholdVersion,
    estimate,
    in_force,
)
from running.domain.parameters import Parameters
from running.domain.plan import PlanStatus

WAITING = frozenset({PlanStatus.ACTIVE, PlanStatus.PROPOSED, PlanStatus.GENERATING})


def _in_reprise(tx: Tx, athlete_id: UUID) -> bool:
    """The Mode Reprise in progress, or a reprise waiting for its acceptance."""
    return any(plan.recovery is not None for plan in tx.plans(athlete_id, WAITING))


def _anchor(versions: list[ThresholdVersion]) -> date | None:
    """The last estimate or confirmation: older efforts trigger nothing (AD-27)."""
    days = [v.estimated_on for v in versions] + [
        v.effective_from for v in versions if v.effective_from is not None
    ]
    return max(days, default=None)


def new_best(efforts: list[Effort], after: date, parameters: Parameters) -> bool:
    """A run after `after` that beats the best of the 16 weeks before it."""
    window = timedelta(days=parameters.threshold_window_days)
    for e in efforts:
        if e.day <= after or e.distance_m not in parameters.threshold_distances_m:
            continue
        before = [
            o.time_s
            for o in efforts
            if o.distance_m == e.distance_m
            and o.basis == e.basis
            and e.day - window <= o.day < e.day
        ]
        if before and e.time_s < min(before):
            return True
    return False


def review(store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID) -> bool:
    """True when new paces were proposed."""
    with store.transaction() as tx:
        if _in_reprise(tx, athlete_id):
            return False
        versions = tx.thresholds(athlete_id)
        day = today(tx, clock, athlete_id)
        current = in_force(versions, day)
        anchor = _anchor(versions)
        _, p = current_parameters(tx, athlete_id, clock.now())
    if current is None or anchor is None:
        return False
    efforts = _efforts(facts, day, p)
    if new_best(efforts, anchor, p):
        origin = Origin.BEST_EFFORT
    elif (day - anchor).days >= p.threshold_review_days:
        origin = Origin.PERIODIC
    else:
        return False
    found = estimate(efforts, day, p, p.threshold_window_days)
    if not isinstance(found, Estimate):
        return False  # too few distances: the review waits for more runs
    reason = (
        f"Nouveau meilleur effort. {found.reason}"
        if origin is Origin.BEST_EFFORT
        else f"Revue périodique. {found.reason}"
    )
    with store.transaction() as tx:
        if new_paces.propose(tx, clock, athlete_id, found.s_per_km, reason, origin):
            return True
        parameter_set_id, _ = current_parameters(tx, athlete_id, clock.now())
        gap = abs(found.s_per_km - current.s_per_km)
        tx.add_threshold(
            athlete_id,
            ThresholdVersion(
                uuid.uuid7(),
                found.s_per_km,
                origin,
                ThresholdStatus.REJECTED,
                f"{reason} Écart de {gap} s/km : sous le minimum, rien n'est proposé.",
                day,
                None,
                None,
            ),
            parameter_set_id,
            clock.now(),
        )
    return False
