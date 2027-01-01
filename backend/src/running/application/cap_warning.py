"""The ⚠️ of story 4.10, read with the Plan: a warning computed on the current state,
so it goes away by itself (FR18). No proposal yet: that is story 6.x (AD-4)."""

from datetime import datetime, time, timedelta
from uuid import UUID

from running.application.calendar_day import today
from running.application.feelings import hidden
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store
from running.domain.cap_warning import Reference, Upcoming, cap_warnings
from running.domain.plan import PlanStatus, WorkoutStatus


def plan_cap_warnings(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> dict[UUID, str]:
    with store.transaction() as tx:
        active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
        if not active:
            return {}
        day = today(tx, clock, athlete_id)
        # The version the Plan pins (AD-11), as « Plafond dépassé » reads it.
        p = tx.parameters(active[0].parameter_set_id)
        assert p is not None
        waiting = hidden(tx, athlete_id).activity_ids
        races = {
            a.icu_activity_id
            for a in tx.attachments(athlete_id)
            if a.workout_id is not None
            and (w := tx.workout(a.workout_id)) is not None
            and w.kind.value == "race"
        }
        upcoming = [
            Upcoming(w.id, w.day, w.kind, w.distance_m)
            for w in tx.workouts(active[0].id)
            if w.status is WorkoutStatus.PLANNED and w.day >= day
        ]
    if not upcoming:
        return {}
    since = day - timedelta(days=p.run_cap_window_days)
    done = [
        Reference(r.started_at.date(), r.distance_m, r.icu_activity_id in waiting)
        for r in facts.received_runs(datetime.combine(since, time()))
        if r.icu_activity_id not in races  # the Épreuve's run is no reference
    ]
    return cap_warnings(done, upcoming, day, p)
