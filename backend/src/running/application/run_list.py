"""The Courses as lists show them (story 4.12): « Dernier feedback », the week's
Courses libres. A run waiting for its Ressenti shows no figure (AD-23)."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import UUID

from running.application.ports.store import Store
from running.domain.attachment import AttachmentStatus


@dataclass(frozen=True)
class RunItem:
    icu_activity_id: str
    started_at: datetime
    day: date
    workout_id: UUID | None  # None for a Course libre
    workout_name: str | None
    feeling_pending: bool  # « Ressenti à donner »: no figure
    distance_m: int | None  # None while the Ressenti waits


def recent_runs(store: Store, athlete_id: UUID, limit: int = 20) -> list[RunItem]:
    """The eligible runs, newest first."""
    with store.transaction() as tx:
        attachments = sorted(
            tx.attachments(athlete_id), key=lambda a: a.started_at, reverse=True
        )[:limit]
        out = []
        for a in attachments:
            linked = a.status is AttachmentStatus.CONFIRMED and a.workout_id is not None
            w = tx.workout(a.workout_id) if linked and a.workout_id else None
            out.append(
                RunItem(
                    a.icu_activity_id,
                    a.started_at,
                    a.day,
                    w.id if w else None,
                    str(w.snapshot.get("name", "")) if w else None,
                    not a.locked,
                    a.distance_m if a.locked else None,
                )
            )
    return out


def last_feedback(store: Store, athlete_id: UUID) -> RunItem | None:
    """The newest run whose Ressenti is given: its Feedback is the latest one."""
    return next(
        (r for r in recent_runs(store, athlete_id) if not r.feeling_pending), None
    )


def free_runs_by_week(
    store: Store, athlete_id: UUID, first: date, last: date
) -> dict[date, list[RunItem]]:
    """The Courses libres between two days, by Monday: shown, never counted."""
    by: dict[date, list[RunItem]] = {}
    for r in recent_runs(store, athlete_id, limit=500):
        if r.workout_id is None and first <= r.day <= last:
            monday = r.day - timedelta(days=r.day.weekday())
            by.setdefault(monday, []).append(r)
    for runs in by.values():
        runs.sort(key=lambda r: r.started_at)
    return by
