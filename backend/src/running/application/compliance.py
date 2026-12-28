"""evaluate_compliances (FR13, AD-22): the only use case that writes compliance."""

from uuid import UUID

from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store
from running.domain.attachment import Attachment, AttachmentStatus
from running.domain.compliance import (
    Compliance,
    StoredCompliance,
    evaluate,
    unplanned,
)
from running.domain.plan import StoredWorkout
from running.domain.session import SessionType

DECIDED = frozenset(
    {AttachmentStatus.CONFIRMED, AttachmentStatus.REJECTED, AttachmentStatus.UNPLANNED}
)


def evaluate_compliances(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> int:
    """One Conformité per decided run; a proposed one waits for its answer (4.3).

    Computed again only when the run's Séance changed and its Ressenti is not given:
    after the Ressenti, the Conformité shown never moves (AD-22)."""
    with store.transaction() as tx:
        known = {c.icu_activity_id: c for c in tx.compliances(athlete_id)}
        todo: list[tuple[Attachment, StoredWorkout | None]] = []
        for a in tx.attachments(athlete_id):
            if a.status not in DECIDED:
                continue
            target = a.workout_id if a.status is AttachmentStatus.CONFIRMED else None
            done = known.get(a.icu_activity_id)
            if done is not None and (done.workout_id == target or a.locked):
                continue
            workout = tx.workout(target) if target else None
            if workout is not None and workout.kind is SessionType.RACE:
                continue  # an Épreuve: its chrono, never a Conformité (FR13)
            todo.append((a, workout))
        if not todo:
            return 0
        parameter_set_id, parameters = current_parameters(tx, athlete_id, clock.now())
    results: list[StoredCompliance] = []
    for a, workout in todo:
        result: Compliance = (
            evaluate(workout.blocks, facts.laps(a.icu_activity_id), parameters)
            if workout is not None
            else unplanned()
        )
        results.append(
            StoredCompliance(a.icu_activity_id, workout.id if workout else None, result)
        )
    with store.transaction() as tx:
        for c in results:
            tx.save_compliance(athlete_id, c, parameter_set_id, clock.now())
    return len(results)
