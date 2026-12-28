"""Runs and their Ressenti (stories 4.1 to 4.3): the figures wait for it (AD-23)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel

from running.api.problems import problems
from running.api.proposals import PendingProposalOut, proposal_out
from running.api.services import S
from running.application import feedback, feelings, notes, overload, proposals
from running.application.compliance import evaluate_compliances
from running.application.run_detail import run_detail
from running.application.run_list import last_feedback, recent_runs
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
    # Then the proposals, one sheet at a time in this order, only once nothing
    # above waits (AD-18); « Décider plus tard » keeps one here, auto_open false.
    proposals: list[PendingProposalOut]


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
    attachments = feelings.pending_attachments(s.store, s.current_athlete())
    shown = (
        []
        if pending or attachments
        else proposals.pending(s.store, s.decision_facts, s.clock, s.current_athlete())
    )
    return PendingActionsOut(
        proposals=[proposal_out(p) for p in shown],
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
            for a in attachments
        ],
    )


@router.post("/attachments/{icu_activity_id}/answer", responses=problems(404, 409))
def post_attachment_answer(icu_activity_id: str, body: AnswerIn, s: S) -> AttachmentOut:
    """« C'est ta séance de … ? » : one tap, then the Ressenti of this run (FR11)."""
    a = feelings.answer_attachment(
        s.store, s.jobs(), s.clock, s.current_athlete(), icu_activity_id, body.yes
    )
    evaluate_compliances(s.store, s.decision_facts, s.clock, s.current_athlete())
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
        s.store,
        s.jobs(),
        s.clock,
        s.current_athlete(),
        body.icu_activity_id,
        Feeling(body.value),
    )
    # The third 🥵 may open an overload episode (story 8.2, AD-29).
    overload.evaluate(s.store, s.decision_facts, s.clock, s.current_athlete())
    return FeelingOut(
        icu_activity_id=given.icu_activity_id,
        value=given.value.value,  # type: ignore[arg-type]
        recorded_at=given.recorded_at,
    )


class RunBlockOut(BaseModel):
    index: int
    kind: Literal["warmup", "active", "recovery", "cooldown"]
    verdict: Literal["respected", "off_target", "not_judged"]
    basis: Literal["gap", "raw", "hr"]
    # s/km for a pace Bloc, % of time in range for a heart-rate Bloc
    measured: int | None
    low: int
    high: int
    drift: bool


class FigureOut(BaseModel):
    # hr_at_pace and decoupling are trends (« tendance »), shown only (AD-26)
    kind: Literal[
        "pace_vs_target",
        "time_in_zone",
        "distance",
        "average_pace",
        "average_hr",
        "hr_at_pace",
        "decoupling",
        "chrono",
    ]
    value: int
    low: int | None
    high: int | None


class StateOut(BaseModel):
    feeling: Literal["easy", "normal", "hard"]
    respected: bool | None  # None: « Ressenti seul », nothing to compare
    label: str


class RepOut(BaseModel):
    number: int
    pace_s_per_km: int
    low: int
    high: int
    off_target: bool  # « ✗ » on the graph


class PointOut(BaseModel):
    t_s: int
    pace_s_per_km: int | None
    hr: int | None


class ChartOut(BaseModel):
    """The graph by type (story 4.17); `message` replaces a misleading curve."""

    kind: Literal["reps", "hr_pace", "hr", "pace", "none"]
    reps: list[RepOut]
    points: list[PointOut]
    hr_low: int | None
    hr_high: int | None
    message: str | None


class RunDetailOut(BaseModel):
    """The run after its Ressenti: Bloc by Bloc, its figures, the État du jour."""

    icu_activity_id: str
    started_at: datetime
    workout_id: UUID | None
    workout_name: str | None
    session_type: str | None
    compliance_status: Literal["evaluated", "not_evaluable"] | None
    score_pct: int | None
    respected: bool | None
    blocks: list[RunBlockOut]
    global_reason: str | None
    temperature_c: float | None
    raw_pace: bool
    figures: list[FigureOut]
    state: StateOut
    intervals_url: str
    chart: ChartOut
    race: bool = False  # the Épreuve: chrono aimed and done, no Conformité (FR13)


@router.get("/runs/{icu_activity_id}", responses=problems(404, 409))
def get_run(icu_activity_id: str, s: S) -> RunDetailOut:
    """409 FEELING_REQUIRED until the Ressenti is given (AD-23)."""
    d = run_detail(
        s.store,
        s.decision_facts,
        s.descriptive_facts,
        s.current_athlete(),
        icu_activity_id,
    )
    c = d.compliance
    return RunDetailOut(
        icu_activity_id=d.icu_activity_id,
        started_at=d.started_at,
        workout_id=d.workout_id,
        workout_name=d.workout_name,
        session_type=d.session_type.value if d.session_type else None,
        compliance_status=c.status.value if c else None,  # type: ignore[arg-type]
        score_pct=c.score_pct if c else None,
        respected=c.respected if c else None,
        blocks=[
            RunBlockOut(
                index=b.step.index,
                kind=b.kind.value,  # type: ignore[arg-type]
                verdict=b.step.verdict.value,  # type: ignore[arg-type]
                basis=b.step.basis.value,  # type: ignore[arg-type]
                measured=b.step.measured,
                low=b.step.low,
                high=b.step.high,
                drift=b.drift,
            )
            for b in d.blocks
        ],
        global_reason=d.global_reason,
        temperature_c=round(d.temperature_c, 1)
        if d.temperature_c is not None
        else None,
        raw_pace=d.raw_pace,
        figures=[
            FigureOut(
                kind=f.kind.value,  # type: ignore[arg-type]
                value=f.value,
                low=f.low,
                high=f.high,
            )
            for f in d.figures
        ],
        state=StateOut(
            feeling=d.state.feeling.value,  # type: ignore[arg-type]
            respected=d.state.respected,
            label=d.state.label,
        ),
        intervals_url=d.intervals_url,
        chart=ChartOut(
            kind=d.chart.kind.value,  # type: ignore[arg-type]
            reps=[
                RepOut(
                    number=r.number,
                    pace_s_per_km=r.pace_s_per_km,
                    low=r.low,
                    high=r.high,
                    off_target=r.off_target,
                )
                for r in d.chart.reps
            ],
            points=[
                PointOut(t_s=p.t_s, pace_s_per_km=p.pace_s_per_km, hr=p.hr)
                for p in d.chart.points
            ],
            hr_low=d.chart.hr_low,
            hr_high=d.chart.hr_high,
            message=d.chart.message,
        ),
        race=d.race,
    )


class FeedbackOut(BaseModel):
    """« Mon avis (IA) »: polled while it is written (no push, AD-6)."""

    status: Literal["generating", "ready", "failed", "stopped"]
    strength: str | None
    improvement: str | None
    consequence: str | None
    # rejected: « avis indisponible » ; technical: « erreur d'analyse »
    failure_cause: Literal["rejected", "technical"] | None
    can_relaunch: bool


def _feedback_out(v: feedback.FeedbackView) -> FeedbackOut:
    return FeedbackOut(
        status=v.status.value,  # type: ignore[arg-type]
        strength=v.text.strength if v.text else None,
        improvement=v.text.improvement if v.text else None,
        consequence=v.text.consequence if v.text else None,
        failure_cause=v.failure_cause.value if v.failure_cause else None,  # type: ignore[arg-type]
        can_relaunch=v.can_relaunch,
    )


@router.get("/runs/{icu_activity_id}/feedback", responses=problems(404, 409))
def get_feedback(icu_activity_id: str, s: S) -> FeedbackOut:
    athlete = s.current_athlete()
    return _feedback_out(
        feedback.feedback_view(s.store, s.jobs(), s.clock, athlete, icu_activity_id)
    )


@router.post("/runs/{icu_activity_id}/feedback/relaunch", responses=problems(404, 409))
def post_feedback_relaunch(icu_activity_id: str, s: S) -> FeedbackOut:
    """« Relancer »: twice at most, with an active Plan (FR14)."""
    athlete = s.current_athlete()
    feedback.relaunch_feedback(s.store, s.jobs(), s.clock, athlete, icu_activity_id)
    return _feedback_out(
        feedback.feedback_view(s.store, s.jobs(), s.clock, athlete, icu_activity_id)
    )


@router.post("/runs/{icu_activity_id}/feedback/stop", responses=problems(404, 409))
def post_feedback_stop(icu_activity_id: str, s: S) -> FeedbackOut:
    """« Arrêter l'analyse »: avis indisponible."""
    athlete = s.current_athlete()
    feedback.stop_feedback(s.store, s.clock, athlete, icu_activity_id)
    return _feedback_out(
        feedback.feedback_view(s.store, s.jobs(), s.clock, athlete, icu_activity_id)
    )


class RunItemOut(BaseModel):
    icu_activity_id: str
    started_at: datetime
    workout_id: UUID | None  # None: Course libre
    workout_name: str | None
    feeling_pending: bool  # « Ressenti à donner »: no figure
    distance_m: int | None


class RunsOut(BaseModel):
    """« Dernier feedback » and the latest runs (story 4.12, UX-DR29)."""

    last_feedback: RunItemOut | None
    runs: list[RunItemOut]


def _item(r) -> RunItemOut:
    return RunItemOut(
        icu_activity_id=r.icu_activity_id,
        started_at=r.started_at,
        workout_id=r.workout_id,
        workout_name=r.workout_name,
        feeling_pending=r.feeling_pending,
        distance_m=r.distance_m,
    )


@router.get("/runs")
def get_runs(s: S) -> RunsOut:
    athlete = s.current_athlete()
    last = last_feedback(s.store, athlete)
    return RunsOut(
        last_feedback=_item(last) if last else None,
        runs=[_item(r) for r in recent_runs(s.store, athlete)],
    )


class NoteIO(BaseModel):
    """« Mes notes »: saved when the field is left (UX-DR38)."""

    text: str


@router.get("/runs/{icu_activity_id}/note", responses=problems(404))
def get_note(icu_activity_id: str, s: S) -> NoteIO:
    return NoteIO(text=notes.read_note(s.store, s.current_athlete(), icu_activity_id))


@router.put("/runs/{icu_activity_id}/note", responses=problems(404, 422))
def put_note(icu_activity_id: str, body: NoteIO, s: S) -> NoteIO:
    kept = notes.save_note(
        s.store, s.clock, s.current_athlete(), icu_activity_id, body.text
    )
    return NoteIO(text=kept)
