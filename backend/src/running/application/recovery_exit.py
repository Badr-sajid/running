"""Leaving the Mode Reprise (story 7.8, AD-28, FR24): run after each sync, and only
there. On the day the mode ends, it ends without a message; the threshold is then
estimated once, on the runs of the reprise alone (AR58)."""

from dataclasses import replace
from uuid import UUID

from running.application import new_paces
from running.application.calendar_day import today
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store
from running.application.threshold import _efforts
from running.domain.pace_threshold import Estimate, Origin, estimate
from running.domain.plan import PlanStatus
from running.domain.recovery import recovery_end_on


def review(store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID) -> bool:
    """True when the mode ended now."""
    with store.transaction() as tx:
        active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        if not active or active[0].recovery is None:
            return False
        plan = active[0]
        marks = plan.recovery
        assert marks is not None
        p = tx.parameters(plan.parameter_set_id)
        assert p is not None
        day = today(tx, clock, athlete_id)
        if day < recovery_end_on(marks, p):
            return False
        tx.save_plan(replace(plan, recovery=None))
    # Only the efforts since the comeback: none from before the break (AR58).
    window = (day - marks.started_on).days
    found = estimate(_efforts(facts, day, p), day, p, window)
    if not isinstance(found, Estimate):
        return True  # too few efforts: the threshold stays, « Corriger » is there
    with store.transaction() as tx:
        new_paces.propose(
            tx,
            clock,
            athlete_id,
            found.s_per_km,
            f"Fin du Mode Reprise : {found.reason}",
            Origin.PERIODIC,
        )
    return True
