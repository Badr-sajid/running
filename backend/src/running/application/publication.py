"""Publication through the outbox, the only way to write to intervals.icu (AD-5, AR23).

A Plan change writes its outbox rows in its own transaction; this job sends them, in
order. Upserts and deletes are idempotent by external_id, so a row sent twice after
a crash never makes a second event (story 3.12).
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from uuid import UUID

from running.application.calendar_day import today
from running.application.ports.calendar import (
    Calendar,
    CalendarRefused,
    CalendarUnavailable,
)
from running.application.ports.clock import Clock
from running.application.ports.jobs import Jobs
from running.application.ports.store import Store
from running.domain.plan import (
    PlanStatus,
    PublicationStatus,
    StoredWorkout,
    WorkoutStatus,
)
from running.domain.session import to_published
from running.domain.workout import Workout

log = logging.getLogger(__name__)

BATCH = 1000  # a whole Plan replaced by another, in one run


DISABLED = "PUBLICATION_DISABLED"
# A Séance the app cannot write as a calendar event: a bug of ours, not an outage.
INVALID = "WORKOUT_INVALID"


@dataclass(frozen=True)
class PublicationView:
    status: PublicationStatus
    pending: int

    @property
    def disabled(self) -> bool:
        return self.status.code == DISABLED


def mark_disabled(store: Store, clock: Clock, athlete_id: UUID) -> None:
    """PUBLICATION_DISABLED in Synchro: an information, not a ⚠️ (AD-5, AR59). Only
    the publication task reads the setting; it writes this when it starts too."""
    with store.transaction() as tx:
        status = tx.publication_status(athlete_id)
        if status.code != DISABLED:
            tx.save_publication_status(
                athlete_id, replace(status, ok=None, code=DISABLED), clock.now()
            )


def mark_enabled(store: Store, clock: Clock, athlete_id: UUID) -> None:
    with store.transaction() as tx:
        status = tx.publication_status(athlete_id)
        if status.code == DISABLED:
            tx.save_publication_status(
                athlete_id, replace(status, code=None), clock.now()
            )


def _event(workout: StoredWorkout) -> Workout:
    try:
        return Workout(
            id=workout.id,
            day=workout.day,
            name=str(workout.snapshot.get("name", "Séance")),
            blocks=to_published(workout.blocks),
        )
    except ValueError as error:
        # One unreadable Séance never holds back the others (FR10).
        log.exception("workout %s cannot be published", workout.id)
        raise CalendarRefused(str(error), INVALID) from error


def publish_pending(
    store: Store,
    calendar: Callable[[], Calendar],
    clock: Clock,
    athlete_id: UUID,
    enabled: bool,
) -> int:
    """Send the pending rows; stop at the first failure, kept for the next run. A row
    refused for itself is kept too, but lets the next ones leave.
    Disabled (PUBLICATION_ENABLED false, AR59): nothing leaves, rows wait."""
    if not enabled:
        mark_disabled(store, clock, athlete_id)
        return 0
    with store.transaction() as tx:
        rows = tx.pending_publications(athlete_id, BATCH)
    if not rows:
        return 0
    target = calendar()
    sent = 0
    refused: str | None = None
    for row in rows:
        with store.transaction() as tx:
            workout = tx.workout(row.workout_id)
        assert workout is not None
        try:
            if row.operation == "upsert" and workout.status is WorkoutStatus.PLANNED:
                target.upsert(_event(workout))
            else:
                target.delete(workout.id)
        except CalendarUnavailable as error:
            with store.transaction() as tx:
                tx.publication_failed(row.id, error.code)
                status = tx.publication_status(athlete_id)
                tx.save_publication_status(
                    athlete_id, replace(status, ok=False, code=error.code), clock.now()
                )
            if isinstance(error, CalendarRefused):
                refused = error.code
                continue
            return sent
        with store.transaction() as tx:
            tx.publication_done(row.id, clock.now())
            status = tx.publication_status(athlete_id)
            last = (
                workout.id
                if row.operation == "upsert"
                else status.last_published_workout
            )
            tx.save_publication_status(
                athlete_id,
                PublicationStatus(refused is None, refused, clock.now(), last),
                clock.now(),
            )
        sent += 1
    return sent


def resync(store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID) -> int:
    """« Resynchroniser »: every planned Séance of the active Plan from today on, again
    (upserts by external_id: no Séance twice). Refused while publication is off."""
    with store.transaction() as tx:
        if tx.publication_status(athlete_id).code == DISABLED:
            raise PublicationDisabled()
        day = today(tx, clock, athlete_id)
        for plan in tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE})):
            for w in tx.workouts(plan.id):
                if w.status is WorkoutStatus.PLANNED and w.day >= day:
                    tx.enqueue_publication(athlete_id, w.id, "upsert", clock.now())
    return jobs.request_publication(athlete_id)


class PublicationDisabled(Exception):
    code = "PUBLICATION_DISABLED"


def publication_view(store: Store, athlete_id: UUID) -> PublicationView:
    with store.transaction() as tx:
        status = tx.publication_status(athlete_id)
        pending = len(tx.pending_publications(athlete_id, 1000))
    return PublicationView(status, pending)
