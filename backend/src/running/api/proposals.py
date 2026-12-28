"""Proposals and Imprévus (epic 6, AD-4, AD-18): shown, put off, refused, confirmed."""

from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from running.api.plans import WorkoutSummary, _summary
from running.api.problems import problems
from running.api.services import S
from running.application import (
    ai_edit,
    disruption,
    plans,
    proposals,
    revision_advice,
)
from running.domain.proposal import ProposalKind


class ChangeOut(BaseModel):
    """One Séance, before and after: after_day is None when it is cancelled."""

    workout_id: UUID
    name: str
    day: date
    distance_m: int
    after_name: str | None
    after_day: date | None
    after_distance_m: int | None


class PendingProposalOut(BaseModel):
    id: UUID
    kind: ProposalKind
    subject: str
    why: str
    changes: list[ChangeOut]
    expires_on: date | None  # the end of its day, for the ones the athlete asked
    ends_on: date | None  # a protocol's end (story 6.5)
    digest: str  # sent back with « Confirmer »: the effect that was shown
    auto_open: bool  # false once « Décider plus tard »
    # New paces (stories 7.8, 8.5): the threshold in force, then the one proposed.
    threshold_from_s_per_km: int | None = None
    threshold_to_s_per_km: int | None = None


class LastMinuteOut(BaseModel):
    workout: WorkoutSummary | None
    none_reason: str | None


class LastMinuteIn(BaseModel):
    choice: Literal["cancel", "move"]


class SickOut(BaseModel):
    alarm_signs: str  # shown before the buttons (FR17)
    today: WorkoutSummary | None  # today's Séance: shortened or cancelled if mild


class SickIn(BaseModel):
    fever: bool  # « fièvre ou symptômes sous le cou »
    today_choice: Literal["shorten", "cancel"] | None = None


class InjuryLevelOut(BaseModel):
    value: Literal["serious", "light", "other"]
    label: str
    criteria: str


class InjuryOut(BaseModel):
    levels: list[InjuryLevelOut]  # one question, with the criteria of each (FR17)
    consult: str


class InjuryIn(BaseModel):
    # « Autre » leads to « suspend » here, or to « Arrêter le plan ».
    severity: Literal["serious", "light", "suspend"]


class AiEditIn(BaseModel):
    instruction: str  # « réduis la semaine 6 »


class AiEditAccepted(BaseModel):
    job_id: int  # GET /jobs/{id}: step « proposal:<id> », or an error_code


class AdvisedRevision(BaseModel):
    plan_id: UUID  # the revision: generating, or already proposed
    status: str


class ConfirmationIn(BaseModel):
    digest: str


def proposal_out(shown: proposals.Shown) -> PendingProposalOut:
    p, e = shown.proposal, shown.effect
    return PendingProposalOut(
        id=p.id,
        kind=p.kind,
        subject=e.subject,
        why=e.why,
        changes=[
            ChangeOut(
                workout_id=c.workout_id,
                name=c.name,
                day=c.day,
                distance_m=c.distance_m,
                after_name=c.after_name,
                after_day=c.after_day,
                after_distance_m=c.after_distance_m,
            )
            for c in e.changes
        ],
        expires_on=p.expires_on,
        ends_on=e.ends_on,
        digest=e.digest,
        auto_open=shown.auto_open,
        threshold_from_s_per_km=e.threshold[0] if e.threshold else None,
        threshold_to_s_per_km=e.threshold[1] if e.threshold else None,
    )


router = APIRouter()


@router.get("/last-minute")
def get_last_minute(s: S) -> LastMinuteOut:
    """« Empêchement › Dernière minute »: the Séance the question names (FR17)."""
    target = disruption.last_minute_target(s.store, s.clock, s.current_athlete())
    return LastMinuteOut(
        workout=_summary(target.workout) if target.workout else None,
        none_reason=target.none_reason,
    )


@router.post(
    "/last-minute", status_code=status.HTTP_201_CREATED, responses=problems(409)
)
def post_last_minute(body: LastMinuteIn, s: S) -> PendingProposalOut:
    """« Annuler » or « Déplacer »: a proposal with its why, nothing changed yet."""
    proposal, effect = disruption.propose_last_minute(
        s.store, s.decision_facts, s.clock, s.current_athlete(), body.choice
    )
    return proposal_out(proposals.Shown(proposal, effect))


@router.get("/sick")
def get_sick(s: S) -> SickOut:
    """« Malade »: the alarm signs, and today's Séance if there is one."""
    target = disruption.last_minute_target(s.store, s.clock, s.current_athlete())
    today = plans.local_today(s.store, s.clock, s.current_athlete())
    w = target.workout
    return SickOut(
        alarm_signs=disruption.ALARM_SIGNS,
        today=_summary(w) if w is not None and w.day == today else None,
    )


@router.post("/sick", status_code=status.HTTP_201_CREATED, responses=problems(409))
def post_sick(body: SickIn, s: S) -> PendingProposalOut:
    """A protocol proposed with its end date; a new one replaces the open one."""
    proposal, effect = disruption.propose_sick(
        s.store,
        s.decision_facts,
        s.clock,
        s.current_athlete(),
        body.fever,
        body.today_choice,
    )
    return proposal_out(proposals.Shown(proposal, effect))


@router.get("/injury")
def get_injury() -> InjuryOut:
    """« Blessé »: how strong is the pain? Never a diagnosis."""
    return InjuryOut(
        levels=[
            InjuryLevelOut(value=v, label=label, criteria=c)  # type: ignore[arg-type]
            for v, label, c in disruption.INJURY_LEVELS
        ],
        consult=disruption.CONSULT,
    )


@router.post("/injury", status_code=status.HTTP_201_CREATED, responses=problems(409))
def post_injury(body: InjuryIn, s: S) -> PendingProposalOut:
    """Light: a 7-day protocol; serious or « Autre › Mettre en pause »: the Plan
    waits, its Séances leave the watch. Nothing before « Confirmer »."""
    proposal, effect = disruption.propose_injury(
        s.store, s.decision_facts, s.clock, s.current_athlete(), body.severity
    )
    return proposal_out(proposals.Shown(proposal, effect))


@router.post(
    "/ai-edits", status_code=status.HTTP_202_ACCEPTED, responses=problems(409, 422)
)
def post_ai_edit(body: AiEditIn, s: S) -> AiEditAccepted:
    """« Je regarde ta semaine… »: the answer comes as a proposal (FR22)."""
    job_id = ai_edit.request_ai_edit(
        s.store, s.jobs(), s.clock, s.current_athlete(), body.instruction
    )
    return AiEditAccepted(job_id=job_id)


@router.post(
    "/proposals/{proposal_id}/confirmation",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(404, 409),
)
def post_confirmation(proposal_id: UUID, body: ConfirmationIn, s: S) -> Response:
    """409 PROPOSAL_STALE: the effect changed, read it again; PROPOSAL_EXPIRED."""
    proposals.confirm(
        s.store,
        s.decision_facts,
        s.jobs(),
        s.clock,
        s.current_athlete(),
        proposal_id,
        body.digest,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/proposals/{proposal_id}/refusal",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(404, 409),
)
def post_proposal_refusal(proposal_id: UUID, s: S) -> Response:
    proposals.refuse(
        s.store, s.decision_facts, s.clock, s.current_athlete(), proposal_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/proposals/{proposal_id}/revision",
    status_code=status.HTTP_202_ACCEPTED,
    responses=problems(404, 409),
)
def post_advised_revision(proposal_id: UUID, s: S) -> AdvisedRevision:
    """« Revoir le plan » from the advice (story 7.9): a revision starts; refused
    (409, RECOVERY_TOO_LATE among others), the advice stays open."""
    started = revision_advice.start(
        s.store, s.decision_facts, s.jobs(), s.clock, s.current_athlete(), proposal_id
    )
    return AdvisedRevision(plan_id=started.id, status=started.status.value)


@router.post(
    "/proposals/{proposal_id}/later",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(404, 409),
)
def post_later(proposal_id: UUID, s: S) -> Response:
    """« Décider plus tard »: kept open, no longer opened by itself (FR20)."""
    proposals.later(s.store, s.clock, s.current_athlete(), proposal_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
