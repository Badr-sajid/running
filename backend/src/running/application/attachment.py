"""attach_runs (FR11, AD-22): the only use case that writes run_attachment."""

from uuid import UUID
from zoneinfo import ZoneInfo

from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store
from running.domain.attachment import Candidate, Run, attach
from running.domain.plan import PlanStatus, WorkoutStatus


def attach_runs(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> int:
    """Decide for the eligible runs not attached yet; returns how many rows changed.

    Eligible: started after the first validation of the Profil (AD-15). The
    imported history only serves as facts, and asks for no Ressenti (FR12)."""
    with store.transaction() as tx:
        profile = tx.profile(athlete_id)
    if profile is None or profile.validated_at is None:
        return 0
    zone = ZoneInfo(profile.timezone)
    # started_at is a local wall time: compare it with the local validation time.
    since = profile.validated_at.astimezone(zone).replace(tzinfo=None)
    runs = [
        Run(r.icu_activity_id, r.started_at, r.started_at.date(), r.distance_m)
        for r in facts.received_runs(since)
    ]
    if not runs:
        return 0
    with store.transaction() as tx:
        # Under the Plan lock (AD-4): an acceptance or a stop cannot cross it.
        active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        workouts = (
            [
                Candidate(w.id, w.day, w.kind.value, w.distance_m, w.status)
                for w in tx.workouts(active[0].id)
            ]
            if active
            else []
        )
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        decisions = attach(runs, workouts, tx.attachments(athlete_id), parameters)
        tx.save_attachments(athlete_id, decisions.attachments, clock.now())
        for workout_id in decisions.done:
            tx.set_workout_status(workout_id, WorkoutStatus.DONE)
    return len(decisions.attachments)
