"""The Ressenti gate (FR12, AD-23): one tap per run, before any of its figures."""

from dataclasses import dataclass, replace
from datetime import date, datetime
from uuid import UUID

from running.application.feedback import open_feedback, start_feedback
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.store import Store, Tx
from running.domain.attachment import Attachment, AttachmentStatus
from running.domain.feeling import Feeling, GivenFeeling
from running.domain.plan import PlanStatus, WorkoutStatus


class FeelingError(Exception):
    """`code` is the stable API error code; the message is shown as is."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class PendingFeeling:
    """What the sheet may say: no figure, only the day and the Séance (AD-23)."""

    icu_activity_id: str
    started_at: datetime
    workout_name: str | None  # None for a Course libre


@dataclass(frozen=True)
class Hidden:
    """The runs whose figures wait for their Ressenti."""

    activity_ids: frozenset[str]
    first_day: date | None  # the series of intervals.icu stop the day before


def pending_feelings(store: Store, athlete_id: UUID) -> list[PendingFeeling]:
    """Runs whose attachment is settled and that wait for a Ressenti, oldest first.

    A proposed attachment is asked first (story 4.3): its Ressenti comes after."""
    with store.transaction() as tx:
        out = []
        for a in tx.attachments(athlete_id):
            if a.locked or a.status is AttachmentStatus.PROPOSED:
                continue
            name = None
            if a.status is AttachmentStatus.CONFIRMED and a.workout_id:
                w = tx.workout(a.workout_id)
                name = str(w.snapshot.get("name", "")) if w else None
            out.append(PendingFeeling(a.icu_activity_id, a.started_at, name))
    return out


def hidden(tx: Tx, athlete_id: UUID) -> Hidden:
    """Every eligible run without its Ressenti, proposed ones included."""
    waiting = [a for a in tx.attachments(athlete_id) if not a.locked]
    return Hidden(
        frozenset(a.icu_activity_id for a in waiting),
        min((a.day for a in waiting), default=None),
    )


def hidden_runs(store: Store, athlete_id: UUID) -> Hidden:
    with store.transaction() as tx:
        return hidden(tx, athlete_id)


def record_feeling(
    store: Store,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    icu_activity_id: str,
    value: Feeling,
) -> GivenFeeling:
    """Once per run: a second send returns the first Ressenti, never a new one."""
    with store.transaction() as tx:
        # Under the Plan lock (AD-22): no attachment moves while it is written.
        tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        given = tx.feeling(athlete_id, icu_activity_id)
        if given is not None:
            if given.value is not value:
                raise FeelingError(
                    "FEELING_ALREADY_GIVEN", "Ton ressenti est déjà enregistré."
                )
            return given
        attachment = next(
            (
                a
                for a in tx.attachments(athlete_id)
                if a.icu_activity_id == icu_activity_id
            ),
            None,
        )
        if attachment is None:
            raise FeelingError("RUN_NOT_FOUND", "Course introuvable.")
        if attachment.status is AttachmentStatus.PROPOSED:
            raise FeelingError(
                "ATTACHMENT_PENDING", "Dis d'abord à quelle Séance elle correspond."
            )
        feeling = GivenFeeling(icu_activity_id, value, clock.now())
        tx.add_feeling(athlete_id, feeling)
        # The Feedback is born with its Ressenti, in this transaction (AD-23); its job
        # is queued once committed, and found again by the screen if it is lost.
        open_feedback(tx, athlete_id, icu_activity_id, clock)
    start_feedback(store, jobs, athlete_id, icu_activity_id)
    return feeling


@dataclass(frozen=True)
class LatestRun:
    started_at: datetime
    distance_m: int | None  # None while its Ressenti waits
    moving_time_s: int | None
    figures_hidden: bool


def latest_run(
    store: Store, facts: DecisionFacts, athlete_id: UUID
) -> LatestRun | None:
    run = facts.latest_run()
    if run is None:
        return None
    if run.icu_activity_id in hidden_runs(store, athlete_id).activity_ids:
        return LatestRun(run.started_at, None, None, True)
    return LatestRun(run.started_at, run.distance_m, run.moving_time_s, False)


@dataclass(frozen=True)
class PendingAttachment:
    """« C'est ta séance de … ? » (story 4.3): asked before the Ressenti."""

    icu_activity_id: str
    started_at: datetime
    workout_id: UUID
    workout_name: str
    workout_day: date
    reason: str  # day_before, day_after or short


def pending_attachments(store: Store, athlete_id: UUID) -> list[PendingAttachment]:
    with store.transaction() as tx:
        out = []
        for a in tx.attachments(athlete_id):
            if a.status is not AttachmentStatus.PROPOSED or a.workout_id is None:
                continue
            w = tx.workout(a.workout_id)
            if w is None or a.reason is None:
                continue
            out.append(
                PendingAttachment(
                    a.icu_activity_id,
                    a.started_at,
                    w.id,
                    str(w.snapshot.get("name", "")),
                    w.day,
                    a.reason.value,
                )
            )
    return out


def answer_attachment(
    store: Store,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    icu_activity_id: str,
    yes: bool,
) -> Attachment:
    """« Oui, c'est elle » makes the Séance réalisée, and takes tomorrow's off the
    calendar; « Non, course libre » leaves the Séance as it was (FR11)."""
    removed = False
    with store.transaction() as tx:
        tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        current = next(
            (
                a
                for a in tx.attachments(athlete_id)
                if a.icu_activity_id == icu_activity_id
            ),
            None,
        )
        if current is None:
            raise FeelingError("RUN_NOT_FOUND", "Course introuvable.")
        if (
            current.status is not AttachmentStatus.PROPOSED
            or current.workout_id is None
        ):
            return current  # already answered: a double tap changes nothing
        if not yes:
            answered = replace(current, status=AttachmentStatus.REJECTED)
            tx.save_attachments(athlete_id, [answered], clock.now())
            return answered
        workout = tx.workout(current.workout_id)
        if workout is None or workout.status not in (
            WorkoutStatus.PLANNED,
            WorkoutStatus.MISSED,
        ):
            raise FeelingError(
                "WORKOUT_NOT_OPEN", "Cette Séance n'est plus à faire : course libre."
            )
        answered = replace(current, status=AttachmentStatus.CONFIRMED)
        tx.save_attachments(athlete_id, [answered], clock.now())
        tx.set_workout_status(workout.id, WorkoutStatus.DONE)
        if workout.day > current.day:
            # Tomorrow's Séance is done today: off the watch (AD-22).
            tx.enqueue_publication(athlete_id, workout.id, "delete", clock.now())
            removed = True
    if removed:
        jobs.request_publication(athlete_id)
    return answered
