"""Runs and their Ressenti (stories 4.1 to 4.3): the figures wait for it (AD-23)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel

from running.api.problems import problems
from running.api.services import S
from running.application import feelings
from running.domain.feeling import Feeling

router = APIRouter()


class PendingFeelingOut(BaseModel):
    icu_activity_id: str
    started_at: datetime
    # None for a Course libre. Never a figure of the run before its Ressenti.
    workout_name: str | None


class PendingAttachmentOut(BaseModel):
    icu_activity_id: str
    started_at: datetime
    workout_id: UUID
    workout_name: str
    workout_day: date
    reason: Literal["day_before", "day_after", "short"]


class PendingActionsOut(BaseModel):
    """The automatic sheets, in their order (UX-DR9): the Ressentis of the settled
    runs, oldest first, then the attachments to confirm, each followed by the
    Ressenti of its run."""

    feelings: list[PendingFeelingOut]
    attachments: list[PendingAttachmentOut]


class AnswerIn(BaseModel):
    yes: bool  # « Oui, c'est elle » / « Non, course libre »


class AttachmentOut(BaseModel):
    icu_activity_id: str
    status: Literal["proposed", "confirmed", "rejected", "unplanned"]
    workout_id: UUID | None


class FeelingIn(BaseModel):
    icu_activity_id: str
    value: Literal["easy", "normal", "hard"]


class FeelingOut(BaseModel):
    icu_activity_id: str
    value: Literal["easy", "normal", "hard"]
    recorded_at: datetime


@router.get("/pending-actions")
def get_pending_actions(s: S) -> PendingActionsOut:
    pending = feelings.pending_feelings(s.store, s.current_athlete())
    return PendingActionsOut(
        feelings=[
            PendingFeelingOut(
                icu_activity_id=p.icu_activity_id,
                started_at=p.started_at,
                workout_name=p.workout_name,
            )
            for p in pending
        ],
        attachments=[
            PendingAttachmentOut(
                icu_activity_id=a.icu_activity_id,
                started_at=a.started_at,
                workout_id=a.workout_id,
                workout_name=a.workout_name,
                workout_day=a.workout_day,
                reason=a.reason,  # type: ignore[arg-type]
            )
            for a in feelings.pending_attachments(s.store, s.current_athlete())
        ],
    )


@router.post("/attachments/{icu_activity_id}/answer", responses=problems(404, 409))
def post_attachment_answer(icu_activity_id: str, body: AnswerIn, s: S) -> AttachmentOut:
    """« C'est ta séance de … ? » : one tap, then the Ressenti of this run (FR11)."""
    a = feelings.answer_attachment(
        s.store, s.jobs(), s.clock, s.current_athlete(), icu_activity_id, body.yes
    )
    return AttachmentOut(
        icu_activity_id=a.icu_activity_id,
        status=a.status.value,  # type: ignore[arg-type]
        workout_id=a.workout_id,
    )


@router.post(
    "/feelings", status_code=status.HTTP_201_CREATED, responses=problems(404, 409)
)
def post_feeling(body: FeelingIn, s: S) -> FeelingOut:
    """One tap, kept for good: sent again, the same Ressenti comes back (FR12)."""
    given = feelings.record_feeling(
        s.store, s.clock, s.current_athlete(), body.icu_activity_id, Feeling(body.value)
    )
    return FeelingOut(
        icu_activity_id=given.icu_activity_id,
        value=given.value.value,  # type: ignore[arg-type]
        recorded_at=given.recorded_at,
    )
