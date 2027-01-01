"""Objectif, Plan, Séance, publication and AI cost endpoints (epic 3)."""

from datetime import date, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, Field

from running.api.problems import problems
from running.api.services import S
from running.application import (
    ai_cost,
    disruption,
    edit_workout,
    plans,
    publication,
    review,
    revision,
)
from running.application.cap_warning import plan_cap_warnings
from running.application.run_detail import run_of_workout
from running.application.run_list import RunItem, free_runs_by_week
from running.domain.compliance import flatten
from running.domain.hr_zones import to_five
from running.domain.intensity import IntensityRef, approx_pace
from running.domain.parameters import Parameters
from running.domain.plan import CANCEL_REASONS, PlanRecord, PlanStatus, StoredWorkout
from running.domain.session import (
    PlannedRepeat,
    PlannedStep,
    SessionType,
    Volume,
    VolumeUnit,
    sensations,
)
from running.domain.vdot import LIMITS
from running.domain.workout import StepKind

router = APIRouter()
Day = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
Card = Literal[
    "none", "generating", "failed", "proposed", "active", "suspended", "stopped"
]


# --- models ---


class GoalForm(BaseModel):
    profile_validated: bool
    first_possible_day: date
    available_days: list[Day]
    long_run_day: Day | None


class GoalIn(BaseModel):
    distance_m: int = Field(gt=0, le=250_000)
    time_s: int = Field(gt=0, le=48 * 3600)
    target_day: date
    max_sessions_per_week: int = Field(ge=1, le=7)
    secondary: list[str] = Field(default=[], max_length=5)
    race: bool = False  # « C'est une épreuve » (story 5.1)
    # Shown from the Profil; sent back only when changed here (story 3.5).
    available_days: list[Day] | None = None
    long_run_day: Day | None = None


class GoalOut(BaseModel):
    id: UUID
    distance_m: int
    time_s: int
    target_day: date
    max_sessions_per_week: int
    secondary: list[str]
    race: bool


class GoalCreated(BaseModel):
    goal: GoalOut
    profile_changed: bool


class ChronoIn(BaseModel):
    distance_m: int = Field(gt=0, le=250_000)
    time_s: int = Field(gt=0, le=48 * 3600)
    target_day: date


class EffortOut(BaseModel):
    distance_m: int
    time_s: int
    day: date


class ChronoOut(BaseModel):
    alert: bool
    realistic_time_s: int | None
    required_vdot: float
    current_vdot: float | None
    record: EffortOut | None
    reason: str | None
    limits: str


class Generation(BaseModel):
    plan_id: UUID
    job_id: int | None
    status: str


class Instruction(BaseModel):
    instruction: str = Field(max_length=plans.MAX_INSTRUCTION_LENGTH)


class Acceptance(BaseModel):
    # True once the athlete has confirmed that the active Plan will be cancelled.
    replace_active: bool = False


class WorkoutSummary(BaseModel):
    id: UUID
    day: date
    kind: SessionType
    name: str
    purpose: str
    intensity_ref: str
    distance_m: int
    duration_s: int
    status: str
    # ⚠️ grown past the per-run cap after a missed Séance (story 4.10), one line
    cap_warning: str | None = None
    # The card's « Pourquoi cette séance » and its main target (UX-DR card-seance):
    # the pace of the first fast Bloc, else the heart rate of the main Bloc.
    why: str | None = None
    target_pace: "PaceOut | None" = None
    target_hr_low: int | None = None
    target_hr_high: int | None = None


class FreeRunOut(BaseModel):
    """A Course libre at its date: shown, never counted (story 4.12)."""

    icu_activity_id: str
    day: date
    feeling_pending: bool  # « Ressenti à donner », no figure
    distance_m: int | None


class WeekOut(BaseModel):
    monday: date
    distance_m: int
    duration_s: int
    light: bool
    taper: bool = False  # « affûtage » (story 5.2): not « allégée »
    recovery: bool = False  # « reprise » (story 7.6, AD-28)
    current: bool
    workouts: list[WorkoutSummary]
    free_runs: list[FreeRunOut] = []


class PaceOut(BaseModel):
    low_s_per_km: float
    high_s_per_km: float
    display_s_per_km: int  # the middle, rounded to 5 s


class StaleOut(BaseModel):
    code: str
    message: str


class PlanOut(BaseModel):
    id: UUID
    status: str
    version: int
    step: str | None
    error_code: str | None
    error_message: str | None
    method: str | None
    method_reason: str | None
    rationale: str | None
    goal: GoalOut
    goal_pace: PaceOut
    # The race pace comes from the realistic chrono when the alert was on (FR-9).
    realistic_time_s: int | None
    instructions: list[str]
    threshold_s_per_km: int
    weeks: list[WeekOut]
    stale: StaleOut | None
    created_at: datetime
    activated_at: datetime | None
    # A revision of the current Plan (stories 7.3, 7.4).
    revises_id: UUID | None = None
    not_kept: list[str] = []  # the Séances changed by hand it does not keep
    resuming: bool = False  # « Reprendre » a Plan in pause (story 7.5)


class RevisionOut(BaseModel):
    """« Revoir le plan »: generating, to read, or failed with its cause."""

    plan_id: UUID
    status: Literal["generating", "proposed", "failed"]
    error_message: str | None


class PlanRef(BaseModel):
    plan_id: UUID
    job_id: int | None
    step: str | None


class FailedOut(BaseModel):
    plan_id: UUID
    goal_id: UUID
    code: str | None
    message: str | None
    guard: bool  # « Plan impossible » + « Modifier l'objectif », else « Réessayer »


class ActiveOut(BaseModel):
    plan_id: UUID
    target_day: date
    days_to_goal: int
    today: WorkoutSummary | None
    next: WorkoutSummary | None
    week_done: int  # progress of the week: réalisées over planned (UX-DR29)
    week_total: int
    # The countdown « 10 km · 31 janvier · J-33 » (UX-DR countdown)
    goal_distance_m: int = 0
    goal_race: bool = False
    awaiting_race: bool = False  # « J'attends ta dernière course » (story 5.3)


class SuspendedOut(BaseModel):
    """« Plan en pause » (story 7.2): no Séance du jour, its reason instead."""

    plan_id: UUID
    reason: str
    since: date
    # A serious injury in progress: Nouvel Objectif reminds to consult.
    consult: str | None
    target_day: date


class PlanStateOut(BaseModel):
    """The card the Accueil and the Plan hub show, decided here (AR38)."""

    card: Card
    generating: PlanRef | None
    failed: FailedOut | None
    proposed_plan_id: UUID | None
    active: ActiveOut | None
    stopped_plan_id: UUID | None
    # The stopped Plan went to its end (story 4.9), rather than being stopped.
    stopped_finished: bool
    goal_id: UUID | None
    suspended: SuspendedOut | None = None
    revision: RevisionOut | None = None
    # Cancelled by the date of its Objectif while in pause (story 7.2).
    stopped_expired: bool = False


class StepOut(BaseModel):
    kind: str  # warmup, active, recovery, cooldown
    duration_s: int | None
    distance_m: int | None
    pace: PaceOut | None
    hr_first_zone: int | None
    hr_last_zone: int | None
    hr_low_bpm: int | None
    hr_high_bpm: int | None
    # A heart-rate Bloc: the indicative pace, shown with « ≈ » (story 3.14).
    approx_pace: PaceOut | None


class BlockOut(BaseModel):
    repeat: int | None  # None: one step
    steps: list[StepOut]


class WorkoutOut(WorkoutSummary):
    plan_id: UUID
    sensations: str
    justification: str | None
    blocks: list[BlockOut]
    is_today: bool
    is_past: bool
    can_cancel: bool  # « Annuler la séance »: to come, no run yet (story 4.11)
    can_edit: bool  # « Modifier » › « Déplacer »: not the Épreuve (story 6.1)
    cancel_reason: str | None
    run_id: str | None  # the run that made it réalisée: its screen (story 4.4)


class AiCostOut(BaseModel):
    month_eur: float
    budget_eur: float
    alert: bool
    calls: int


class PublicationOut(BaseModel):
    # None: nothing published yet. With code PUBLICATION_DISABLED: an information.
    ok: bool | None
    code: str | None
    disabled: bool
    last_published_at: datetime | None
    last_published_workout: WorkoutSummary | None
    pending: int
    # The HR zones of intervals.icu differ from the active Plan's: said, no alert;
    # the Séances keep their targets (story 3.16).
    hr_zones_changed: bool


class JobAccepted(BaseModel):
    job_id: int


# --- conversions ---


def _pace(low: float, high: float) -> PaceOut:
    middle = (low + high) / 2
    return PaceOut(
        low_s_per_km=low,
        high_s_per_km=high,
        display_s_per_km=int(5 * round(middle / 5)),
    )


def _goal(record) -> GoalOut:
    g = record.goal
    return GoalOut(
        id=record.id,
        distance_m=g.distance_m,
        time_s=g.time_s,
        target_day=g.target_day,
        max_sessions_per_week=g.max_sessions_per_week,
        secondary=list(g.secondary),
        race=g.race,
    )


def _summary(
    w: StoredWorkout, warnings: dict[UUID, str] | None = None
) -> WorkoutSummary:
    return WorkoutSummary(
        id=w.id,
        day=w.day,
        kind=w.kind,
        name=str(w.snapshot.get("name", "")),
        purpose=w.purpose,
        intensity_ref=w.ref.value,
        distance_m=w.distance_m,
        duration_s=w.duration_s,
        status=w.status.value,
        cap_warning=(warnings or {}).get(w.id),
        why=w.justification,
        **_main_target(w),
    )


def _main_target(w: StoredWorkout) -> dict:
    """The one target the card shows: the work Blocs, the fast one first."""
    steps = flatten(w.blocks)
    work = [x for x in steps if x.kind is StepKind.ACTIVE] or steps
    paced = [x for x in work if x.pace is not None]
    if paced:
        fast = min(paced, key=lambda x: x.pace.low)  # type: ignore[union-attr]
        return {"target_pace": _pace(fast.pace.low, fast.pace.high)}  # type: ignore[union-attr]
    longest = max(work, key=lambda x: x.duration_s or x.distance_m or 0, default=None)
    if longest is None or longest.hr is None:
        return {}
    return {"target_hr_low": longest.hr.low, "target_hr_high": longest.hr.high}


def _step(step: PlannedStep, threshold: int, p: Parameters) -> StepOut:
    approx = None
    if step.hr is not None:
        band = approx_pace(step.hr.last_zone, threshold, p)
        approx = _pace(band.low, band.high)
    return StepOut(
        kind=step.kind.value,
        duration_s=step.duration_s,
        distance_m=step.distance_m,
        pace=_pace(step.pace.low, step.pace.high) if step.pace else None,
        hr_first_zone=step.hr.first_zone if step.hr else None,
        hr_last_zone=step.hr.last_zone if step.hr else None,
        hr_low_bpm=step.hr.low if step.hr else None,
        hr_high_bpm=step.hr.high if step.hr else None,
        approx_pace=approx,
    )


def _plan_out(
    detail: plans.PlanDetail,
    warnings: dict[UUID, str] | None = None,
    free: dict[date, list[RunItem]] | None = None,
) -> PlanOut:
    plan: PlanRecord = detail.plan
    current = detail.today
    return PlanOut(
        id=plan.id,
        status=plan.status.value,
        version=plan.version,
        step=plan.step,
        error_code=plan.error_code,
        error_message=plan.error_message,
        method=plan.method,
        method_reason=plan.method_reason,
        rationale=plan.rationale,
        goal=_goal(detail.goal),
        goal_pace=_pace(plan.goal_pace.low, plan.goal_pace.high),
        realistic_time_s=plan.realistic_time_s,
        instructions=list(plan.instructions),
        threshold_s_per_km=detail.threshold_s_per_km,
        weeks=[
            WeekOut(
                monday=w.monday,
                distance_m=w.distance_m,
                duration_s=w.duration_s,
                light=w.light,
                taper=w.taper,
                recovery=w.recovery,
                current=w.monday <= current < w.monday + timedelta(days=7),
                workouts=[_summary(x, warnings) for x in w.workouts],
                free_runs=[
                    FreeRunOut(
                        icu_activity_id=r.icu_activity_id,
                        day=r.day,
                        feeling_pending=r.feeling_pending,
                        distance_m=r.distance_m,
                    )
                    for r in (free or {}).get(w.monday, [])
                ],
            )
            for w in detail.weeks
        ],
        stale=StaleOut(code=detail.stale.code, message=detail.stale.message)
        if detail.stale
        else None,
        created_at=plan.created_at,
        activated_at=plan.activated_at,
        revises_id=plan.revises_id,
        not_kept=list(detail.not_kept),
        resuming=detail.resuming,
    )


def _generation(plan: PlanRecord) -> Generation:
    return Generation(plan_id=plan.id, job_id=plan.job_id, status=plan.status.value)


def _detail(s: S, plan_id: UUID) -> PlanOut:
    athlete_id = s.current_athlete()
    detail = plans.plan_detail(s.store, s.decision_facts, s.clock, athlete_id, plan_id)
    active = detail.plan.status is PlanStatus.ACTIVE
    warnings = (
        plan_cap_warnings(s.store, s.decision_facts, s.clock, athlete_id)
        if active
        else {}
    )
    free = (
        free_runs_by_week(
            s.store,
            athlete_id,
            detail.weeks[0].monday,
            detail.weeks[-1].monday + timedelta(days=6),
        )
        if active and detail.weeks
        else {}
    )
    return _plan_out(detail, warnings, free)


# --- endpoints ---


@router.get("/goal-form")
def get_goal_form(s: S) -> GoalForm:
    """What « Nouvel Objectif » starts from: the Profil and the first possible day."""
    athlete_id = s.current_athlete()
    with s.store.transaction() as tx:
        profile = tx.profile(athlete_id)
    return GoalForm(
        profile_validated=profile is not None,
        first_possible_day=plans.first_possible_day(s.store, s.clock, athlete_id),
        available_days=sorted(profile.available_days) if profile else [],  # type: ignore[arg-type]
        long_run_day=profile.long_run_day if profile else None,  # type: ignore[arg-type]
    )


@router.post(
    "/goals", status_code=status.HTTP_201_CREATED, responses=problems(409, 422)
)
def post_goal(body: GoalIn, s: S) -> GoalCreated:
    """« Nouvel Objectif » (FR-4): at least 4 weeks ahead; days changed here change
    the Profil."""
    created = plans.create_goal(
        s.store,
        s.clock,
        s.current_athlete(),
        plans.GoalInput(
            distance_m=body.distance_m,
            time_s=body.time_s,
            target_day=body.target_day,
            max_sessions_per_week=body.max_sessions_per_week,
            secondary=tuple(body.secondary),
            race=body.race,
            available_days=frozenset(body.available_days)
            if body.available_days
            else None,
            long_run_day=body.long_run_day,
        ),
    )
    return GoalCreated(
        goal=_goal(created.goal), profile_changed=created.profile_changed
    )


@router.post("/chrono-check")
def post_chrono_check(body: ChronoIn, s: S) -> ChronoOut:
    """Is the chrono realistic (FR-4, AR37)? An alert never blocks the Objectif."""
    check = plans.chrono_check(
        s.store,
        s.decision_facts,
        s.clock,
        s.current_athlete(),
        body.distance_m,
        body.time_s,
        body.target_day,
    )
    return ChronoOut(
        alert=check.alert,
        realistic_time_s=check.realistic_s,
        required_vdot=round(check.required, 1),
        current_vdot=round(check.current, 1) if check.current is not None else None,
        record=EffortOut(
            distance_m=check.record.distance_m,
            time_s=check.record.time_s,
            day=check.record.day,
        )
        if check.record
        else None,
        reason=check.reason,
        limits=LIMITS,
    )


@router.post(
    "/goals/{goal_id}/plans",
    status_code=status.HTTP_202_ACCEPTED,
    responses=problems(404, 409, 422),
)
def post_generation(goal_id: UUID, s: S) -> Generation:
    """« Créer mon plan » (FR-5): refused before the LLM after a stop (FR-24)."""
    return _generation(
        plans.request_generation(
            s.store, s.decision_facts, s.jobs(), s.clock, s.current_athlete(), goal_id
        )
    )


@router.get("/plan-state")
def get_plan_state(s: S) -> PlanStateOut:
    athlete_id = s.current_athlete()
    plans.restart_lost_generation(s.store, s.jobs(), s.clock, athlete_id)
    state = plans.plan_state(s.store, athlete_id)
    active = plans.overview(s.store, s.clock, athlete_id) if state.active else None
    warnings = (
        plan_cap_warnings(s.store, s.decision_facts, s.clock, athlete_id)
        if active
        else {}
    )
    if state.generating:
        card: Card = "generating"
    elif state.proposed:
        card = "proposed"
    elif state.failed and not state.active:
        card = "failed"
    elif active:
        card = "active"
    elif state.suspended:
        card = "suspended"
    elif state.stopped:
        card = "stopped"
    else:
        card = "none"
    failed = state.failed
    return PlanStateOut(
        card=card,
        generating=PlanRef(
            plan_id=state.generating.id,
            job_id=state.generating.job_id,
            step=state.generating.step,
        )
        if state.generating
        else None,
        failed=FailedOut(
            plan_id=failed.id,
            goal_id=failed.goal_id,
            code=failed.error_code,
            message=failed.error_message,
            guard=(failed.error_code or "").startswith("GUARD_"),
        )
        if failed
        else None,
        proposed_plan_id=state.proposed.id if state.proposed else None,
        active=ActiveOut(
            plan_id=active.plan.id,
            target_day=active.goal.goal.target_day,
            days_to_goal=active.days_to_goal,
            today=_summary(active.today_workout, warnings)
            if active.today_workout
            else None,
            next=_summary(active.next_workout, warnings)
            if active.next_workout
            else None,
            week_done=active.week_done,
            week_total=active.week_total,
            goal_distance_m=active.goal.goal.distance_m,
            goal_race=active.goal.goal.race,
            awaiting_race=active.awaiting_race,
        )
        if active
        else None,
        stopped_plan_id=state.stopped.id if state.stopped else None,
        stopped_finished=state.stopped is not None
        and state.stopped.status is PlanStatus.FINISHED,
        goal_id=state.goal.id if state.goal else None,
        suspended=_suspended(s, athlete_id, state.suspended)
        if state.suspended
        else None,
        stopped_expired=state.stopped_expired,
        revision=RevisionOut(
            plan_id=state.revision.id,
            status=state.revision.status.value,  # type: ignore[arg-type]
            error_message=state.revision.error_message,
        )
        if state.revision
        else None,
    )


def _suspended(s: S, athlete_id: UUID, plan: PlanRecord) -> SuspendedOut:
    why = plans.suspension(s.store, athlete_id, plan.id)
    return SuspendedOut(
        plan_id=plan.id,
        reason=why.reason,
        since=why.since,
        consult=disruption.CONSULT if why.serious else None,
        target_day=why.target_day,
    )


@router.get("/plans/{plan_id}", responses=problems(404))
def get_plan(plan_id: UUID, s: S) -> PlanOut:
    """The whole Plan, and why it is no longer up to date if it is not (UX-DR19)."""
    return _detail(s, plan_id)


@router.post(
    "/plans/{plan_id}/refusals",
    status_code=status.HTTP_202_ACCEPTED,
    responses=problems(409, 422),
)
def post_refusal(plan_id: UUID, body: Instruction, s: S) -> Generation:
    """« Régénérer » with a Consigne (FR-6)."""
    return _generation(
        plans.refuse(
            s.store,
            s.decision_facts,
            s.jobs(),
            s.clock,
            s.current_athlete(),
            plan_id,
            body.instruction,
        )
    )


@router.post(
    "/plans/{plan_id}/regenerations",
    status_code=status.HTTP_202_ACCEPTED,
    responses=problems(404, 409, 422),
)
def post_regeneration(plan_id: UUID, s: S) -> Generation:
    """« Réessayer » after a failure, « Régénérer » on a Plan no longer up to date."""
    return _generation(
        plans.regenerate(
            s.store, s.decision_facts, s.jobs(), s.clock, s.current_athlete(), plan_id
        )
    )


@router.post(
    "/plans/{plan_id}/abandon",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(409),
)
def post_abandon(plan_id: UUID, s: S) -> Response:
    """« Abandonner ce plan »: the active Plan does not change."""
    plans.abandon(s.store, s.clock, s.current_athlete(), plan_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/plans/{plan_id}/acceptance", responses=problems(409))
def post_acceptance(plan_id: UUID, body: Acceptance, s: S) -> PlanOut:
    """« Valider le plan » (FR-7): ACTIVE_PLAN_CONFIRM until the athlete confirms.
    A revision answers with the Plan it changed (story 7.4)."""
    accepted = plans.accept(
        s.store,
        s.decision_facts,
        s.jobs(),
        s.clock,
        s.current_athlete(),
        plan_id,
        body.replace_active,
    )
    return _detail(s, accepted.id)


@router.post(
    "/revisions", status_code=status.HTTP_202_ACCEPTED, responses=problems(409, 422)
)
def post_revision(s: S) -> Generation:
    """« Revoir le plan » (FR18): the current Plan goes on meanwhile; one already
    waiting is opened again, without the LLM."""
    return _generation(
        revision.request(
            s.store, s.decision_facts, s.jobs(), s.clock, s.current_athlete()
        )
    )


@router.post(
    "/revisions/{plan_id}/back",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(404),
)
def post_back_to_plan(plan_id: UUID, s: S) -> Response:
    """« Revenir au plan » after a failed revision: nothing changed."""
    revision.back_to_plan(s.store, s.current_athlete(), plan_id, s.clock.now())
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/plans/{plan_id}/stop", responses=problems(409))
def post_stop(plan_id: UUID, s: S) -> PlanOut:
    """« Arrêter le plan »: the last runs first, then the Séances to come go."""
    plans.stop_plan(s.store, s.jobs(), s.clock, s.current_athlete(), plan_id)
    return _detail(s, plan_id)


@router.get("/workouts/{workout_id}", responses=problems(404))
def get_workout(workout_id: UUID, s: S) -> WorkoutOut:
    """A Séance before it is run: purpose, sensations, Blocs (FR-21)."""
    athlete_id = s.current_athlete()
    workout, plan, threshold, p = plans.workout_detail(s.store, athlete_id, workout_id)
    today = plans.local_today(s.store, s.clock, athlete_id)
    blocks = [
        BlockOut(repeat=b.count, steps=[_step(x, threshold, p) for x in b.steps])
        if isinstance(b, PlannedRepeat)
        else BlockOut(repeat=None, steps=[_step(b, threshold, p)])
        for b in workout.blocks
    ]
    return WorkoutOut(
        **_summary(
            workout,
            plan_cap_warnings(s.store, s.decision_facts, s.clock, athlete_id),
        ).model_dump(),
        plan_id=plan.id,
        sensations=sensations(workout.kind, workout.ref),
        justification=workout.justification,
        blocks=blocks,
        is_today=workout.day == today,
        is_past=workout.day < today,
        run_id=run_of_workout(s.store, athlete_id, workout.id),
        can_cancel=plans.can_cancel(s.store, s.clock, athlete_id, workout),
        can_edit=edit_workout.editable(s.store, s.clock, athlete_id, workout),
        cancel_reason=CANCEL_REASONS.get(str(workout.snapshot.get("cancel_reason", "")))
        if workout.status.value == "cancelled"
        else None,
    )


@router.post("/workouts/{workout_id}/cancellation", responses=problems(404, 409))
def post_cancellation(workout_id: UUID, s: S) -> WorkoutOut:
    """« Annuler la séance »: 409 WORKOUT_NOT_CANCELLABLE once a run holds it."""
    plans.cancel_workout(s.store, s.jobs(), s.clock, s.current_athlete(), workout_id)
    return get_workout(workout_id, s)


# --- Move a Séance (story 6.1) ---


class JudgedOut(BaseModel):
    blocking: list[str]  # a safety cap named with the gap: « Enregistrer » off
    warnings: list[str]  # a weekly volume crossed: saved anyway
    infos: list[str]  # off the athlete's habits: the Profil does not change


class DayOptionOut(BaseModel):
    day: date
    state: Literal["current", "possible", "disabled"]
    reason: str | None
    judged: JudgedOut


class MoveOptionsOut(BaseModel):
    week: date
    previous_week: date | None
    next_week: date | None
    days: list[DayOptionOut]


class MoveIn(BaseModel):
    day: date


class EditedOut(BaseModel):
    workout: WorkoutOut
    judged: JudgedOut


def _judged(j: edit_workout.Judged) -> JudgedOut:
    return JudgedOut(
        blocking=list(j.blocking), warnings=list(j.warnings), infos=list(j.infos)
    )


@router.get("/workouts/{workout_id}/move-options", responses=problems(404, 409))
def get_move_options(
    workout_id: UUID, s: S, week: date | None = None
) -> MoveOptionsOut:
    """The days of one week, each judged by the server (UX-DR23, UX-DR24)."""
    o = edit_workout.move_options(
        s.store, s.decision_facts, s.clock, s.current_athlete(), workout_id, week
    )
    return MoveOptionsOut(
        week=o.week,
        previous_week=o.previous_week,
        next_week=o.next_week,
        days=[
            DayOptionOut(
                day=d.day, state=d.state, reason=d.reason, judged=_judged(d.judged)
            )
            for d in o.days
        ],
    )


@router.post("/workouts/{workout_id}/move", responses=problems(404, 409))
def post_move(workout_id: UUID, body: MoveIn, s: S) -> EditedOut:
    """« Enregistrer »: 409 MOVE_REFUSED when a safety cap is crossed."""
    _, judged = edit_workout.move_workout(
        s.store,
        s.decision_facts,
        s.jobs(),
        s.clock,
        s.current_athlete(),
        workout_id,
        body.day,
    )
    return EditedOut(workout=get_workout(workout_id, s), judged=_judged(judged))


# --- Modifier à la main (story 6.2) ---


class RefOptionOut(BaseModel):
    ref: str
    target: StepOut  # the target this intensity gives: never a free value


class KindOptionOut(BaseModel):
    kind: SessionType
    refs: list[RefOptionOut]


class EditOptionsOut(BaseModel):
    kind: SessionType
    ref: str
    volume_amount: int
    volume_unit: Literal["m", "s"]
    kinds: list[KindOptionOut]


class EditIn(BaseModel):
    kind: SessionType
    ref: str
    volume_amount: int = Field(gt=0)
    volume_unit: Literal["m", "s"]

    def edit(self) -> edit_workout.Edit:
        try:
            ref = IntensityRef(self.ref)
        except ValueError as unknown:
            raise plans.PlanError(
                "EDIT_INVALID", "Choisis une intensité de la liste."
            ) from unknown
        return edit_workout.Edit(
            self.kind, ref, Volume(self.volume_amount, VolumeUnit(self.volume_unit))
        )


class EditPreviewOut(BaseModel):
    name: str
    distance_m: int
    duration_s: int
    judged: JudgedOut


@router.get("/workouts/{workout_id}/edit-options", responses=problems(404, 409))
def get_edit_options(workout_id: UUID, s: S) -> EditOptionsOut:
    o = edit_workout.edit_options(s.store, s.clock, s.current_athlete(), workout_id)
    return EditOptionsOut(
        kind=o.current.kind,
        ref=o.current.ref.value,
        volume_amount=o.current.volume.amount,
        volume_unit=o.current.volume.unit.value,
        kinds=[
            KindOptionOut(
                kind=kind,
                refs=[
                    RefOptionOut(
                        ref=ref.value, target=_step(step, o.threshold_s_per_km, o.p)
                    )
                    for ref, step in refs.items()
                ],
            )
            for kind, refs in o.targets.items()
        ],
    )


@router.post("/workouts/{workout_id}/edit-preview", responses=problems(404, 409, 422))
def post_edit_preview(workout_id: UUID, body: EditIn, s: S) -> EditPreviewOut:
    """Judged live as the athlete types: nothing is saved."""
    edited, judged = edit_workout.preview_edit(
        s.store,
        s.decision_facts,
        s.clock,
        s.current_athlete(),
        workout_id,
        body.edit(),
    )
    return EditPreviewOut(
        name=str(edited.snapshot.get("name", "")),
        distance_m=edited.distance_m,
        duration_s=edited.duration_s,
        judged=_judged(judged),
    )


@router.post("/workouts/{workout_id}/edit", responses=problems(404, 409, 422))
def post_edit(workout_id: UUID, body: EditIn, s: S) -> EditedOut:
    """« Enregistrer »: 409 EDIT_REFUSED when a safety cap is crossed."""
    _, judged = edit_workout.save_edit(
        s.store,
        s.decision_facts,
        s.jobs(),
        s.clock,
        s.current_athlete(),
        workout_id,
        body.edit(),
    )
    return EditedOut(workout=get_workout(workout_id, s), judged=_judged(judged))


@router.get("/ai-cost")
def get_ai_cost(s: S) -> AiCostOut:
    """This month's LLM cost against the budget (NFR4): a warning, never a block."""
    cost = ai_cost.ai_cost(s.store, s.clock, s.current_athlete())
    return AiCostOut(**cost.__dict__)


@router.get("/publication")
def get_publication(s: S) -> PublicationOut:
    """The publication side of Synchro (FR-10, AD-5)."""
    athlete_id = s.current_athlete()
    view = publication.publication_view(s.store, athlete_id)
    last = None
    if view.status.last_published_workout:
        with s.store.transaction() as tx:
            found = tx.workout(view.status.last_published_workout)
        last = _summary(found) if found else None
    active = plans.plan_state(s.store, athlete_id).active
    zones = to_five(s.decision_facts.hr_zone_bounds()).bounds
    return PublicationOut(
        hr_zones_changed=active is not None
        and bool(zones)
        and zones != active.hr_zones,
        ok=view.status.ok,
        code=view.status.code,
        disabled=view.disabled,
        last_published_at=view.status.last_published_at,
        last_published_workout=last,
        pending=view.pending,
    )


@router.post(
    "/publication/resync",
    status_code=status.HTTP_202_ACCEPTED,
    responses=problems(409),
)
def post_resync(s: S) -> JobAccepted:
    """« Resynchroniser »: no Séance twice; refused while publication is off."""
    return JobAccepted(
        job_id=publication.resync(s.store, s.jobs(), s.clock, s.current_athlete())
    )


# --- The Bilan (story 5.4) ---


class CancelledOut(BaseModel):
    name: str
    day: date
    reason: str


class RecordOut(BaseModel):
    distance_m: int
    time_s: int
    day: date
    previous_s: int | None = None  # the record it beat


class FreeRunLine(BaseModel):
    icu_activity_id: str
    day: date
    distance_m: int
    feeling: Literal["easy", "normal", "hard"]


class ReviewOut(BaseModel):
    """Frozen once, without AI (FR8, AR28, UX-DR28)."""

    plan_id: UUID
    ended: Literal["finished", "cancelled"]
    first_day: date
    last_day: date
    goal_distance_m: int
    goal_time_s: int
    race: bool
    chrono_s: int | None  # None: « pas de chrono »
    planned_m: int
    done_m: int
    sessions_planned: int
    sessions_done: int
    sessions_missed: int
    cancelled: list[CancelledOut]
    compliance_pct: int | None
    evaluated: int
    not_evaluable: int
    ctl_start: float | None = Field(description="Indicative only (AD-26).")
    ctl_end: float | None = Field(description="Indicative only (AD-26).")
    records: list[RecordOut]
    feelings: dict[str, int]
    free_runs: list[FreeRunLine]
    partial: bool  # intervals.icu did not answer: the runs received only
    respected: int | None = None  # None on a Bilan frozen before it was counted


@router.get("/plans/{plan_id}/review", responses=problems(404, 409))
def get_review(plan_id: UUID, s: S) -> ReviewOut:
    """409 FEELING_REQUIRED (data.pending: the runs) until every Ressenti is given."""
    r = review.plan_review(
        s.store,
        s.decision_facts,
        s.descriptive_facts,
        s.clock,
        s.current_athlete(),
        plan_id,
    )
    return ReviewOut(
        plan_id=UUID(r.plan_id),
        ended=r.ended,  # type: ignore[arg-type]
        first_day=r.first_day,
        last_day=r.last_day,
        goal_distance_m=r.goal_distance_m,
        goal_time_s=r.goal_time_s,
        race=r.race,
        chrono_s=r.chrono_s,
        planned_m=r.planned_m,
        done_m=r.done_m,
        sessions_planned=r.sessions_planned,
        sessions_done=r.sessions_done,
        sessions_missed=r.sessions_missed,
        cancelled=[CancelledOut(**c.__dict__) for c in r.cancelled],
        compliance_pct=r.compliance_pct,
        evaluated=r.evaluated,
        not_evaluable=r.not_evaluable,
        ctl_start=r.ctl_start,
        ctl_end=r.ctl_end,
        records=[RecordOut(**e.__dict__) for e in r.records],
        feelings=r.feelings,
        free_runs=[
            FreeRunLine(
                icu_activity_id=f.icu_activity_id,
                day=f.day,
                distance_m=f.distance_m,
                feeling=f.feeling.value,  # type: ignore[arg-type]
            )
            for f in r.free_runs
        ],
        partial=r.partial,
        respected=r.respected,
    )


class PastPlanOut(BaseModel):
    plan_id: UUID
    ended: Literal["finished", "cancelled"]
    first_day: date
    last_day: date
    weeks: int
    goal_distance_m: int
    race: bool


@router.get("/plan-history")
def get_plan_history(s: S) -> list[PastPlanOut]:
    """Plan › Historique (story 5.5, FR8): newest first; each opens its Bilan."""
    return [
        PastPlanOut(
            plan_id=p.plan_id,
            ended=p.ended,  # type: ignore[arg-type]
            first_day=p.first_day,
            last_day=p.last_day,
            weeks=(p.last_day - p.first_day).days // 7 + 1,
            goal_distance_m=p.goal_distance_m,
            race=p.race,
        )
        for p in review.history(s.store, s.clock, s.current_athlete())
    ]
