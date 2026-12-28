"""Runs and their Ressenti (stories 4.1 to 4.3): the figures wait for it (AD-23)."""

from datetime import datetime
from typing import Literal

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


class PendingActionsOut(BaseModel):
    """The automatic sheets, in their order (UX-DR9): the Ressentis, oldest first."""

    feelings: list[PendingFeelingOut]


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
        ]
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
