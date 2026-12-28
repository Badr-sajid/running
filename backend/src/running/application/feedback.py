"""The Feedback cycle (FR14, AD-7, AD-23): the facts of a run to the LLM, three
checked parts back, at most 3 attempts within 90 s.

The run's own facts only, never « Mes notes » (AD-7). Without a Séance or an active
Plan the Feedback is global: no role in the Plan, no Objectif (AD-23)."""

import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from uuid import UUID

from running.application.parameters import current_parameters
from running.application.plan_generation import CallLog, call_log
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts, RunSummary
from running.application.ports.jobs import Jobs
from running.application.ports.llm import Llm, LlmRequest, LlmUnavailable
from running.application.ports.store import Store, Tx
from running.domain.attachment import AttachmentStatus
from running.domain.compliance import Compliance, Status, Verdict, flatten
from running.domain.feedback import (
    FEEDBACK_SCHEMA,
    FailureCause,
    Feedback,
    FeedbackStatus,
    FeedbackText,
    parse_feedback,
)
from running.domain.feeling import Feeling
from running.domain.llm_output import RejectedOutput, numbers
from running.domain.matrix import WORDS, state_of_day
from running.domain.parameters import Parameters
from running.domain.plan import LlmCallRecord, PlanStatus, StoredWorkout

SYSTEM = """Tu es l'entraîneur de course à pied d'une application personnelle. \
Tu donnes un avis court sur une course que le coureur vient de faire, en trois \
parties : un point fort, un point à améliorer, et la suite.

Règles d'écriture :
- en français, tutoiement, concret, sans flatterie ni jargon non expliqué ;
- chaque partie tient en une ou deux phrases ;
- le point fort s'appuie sur au moins un chiffre des faits ;
- n'écris AUCUN nombre qui ne figure pas dans les faits fournis ; pas de date ;
- tu ne donnes jamais de nouvelle allure ni de nouvelle fréquence cardiaque ;
- tu ne modifies jamais le plan : la suite dit à quoi sert cette course pour la \
prochaine séance ou pour l'objectif, quand il y en a un.

Réponds uniquement avec le JSON demandé."""

KIND_WORDS = {
    "warmup": "échauffement",
    "active": "effort",
    "recovery": "récupération",
    "cooldown": "retour au calme",
}
VERDICT_WORDS = {
    Verdict.RESPECTED: "respecté",
    Verdict.OFF_TARGET: "hors cible",
    Verdict.NOT_JUDGED: "non jugé",
}


@dataclass(frozen=True)
class PlanRole:
    week: int
    weeks: int
    goal_distance_m: int
    goal_time_s: int
    days_to_goal: int
    next_name: str | None


@dataclass(frozen=True)
class FeedbackInput:
    run: RunSummary
    feeling: Feeling
    compliance: Compliance | None
    workout: StoredWorkout | None
    role: PlanRole | None  # None: a global Feedback


def _pace(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02d} /km"


def _duration(seconds: int) -> str:
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _km(metres: int) -> str:
    return f"{metres / 1000:.1f}".replace(".", ",") + " km"


def facts_text(inp: FeedbackInput) -> str:
    r = inp.run
    lines = ["Faits de la course :"]
    lines.append(f"- distance : {_km(r.distance_m)}")
    lines.append(f"- durée en mouvement : {_duration(r.moving_time_s)}")
    if r.distance_m > 0:
        raw = round(r.moving_time_s * 1000 / r.distance_m)
        lines.append(f"- allure moyenne : {_pace(raw)}")
    if r.gap_s_per_km is not None:
        lines.append(f"- allure corrigée du dénivelé : {_pace(r.gap_s_per_km)}")
    if r.average_hr is not None:
        lines.append(f"- fréquence cardiaque moyenne : {r.average_hr} bpm")
    lines.append(f"- ressenti du coureur : {WORDS[inp.feeling]}")
    lines.append(f"- état du jour : {state_of_day(inp.feeling, inp.compliance).label}")
    w = inp.workout
    if w is None:
        lines.append("- course libre : aucune séance prévue à comparer")
    else:
        lines.append(f"Séance prévue : {w.snapshot.get('name', '')}")
        lines.append(f"- but : {w.purpose}")
        lines += _compliance_lines(w, inp.compliance)
    role = inp.role
    if role is None:
        lines.append("Aucun plan actif : avis global, sans objectif.")
    else:
        lines.append("Plan :")
        lines.append(f"- semaine {role.week} sur {role.weeks}")
        lines.append(
            f"- objectif : {_km(role.goal_distance_m)} en"
            f" {_duration(role.goal_time_s)}, dans {role.days_to_goal} jours"
        )
        if role.next_name:
            lines.append(f"- prochaine séance : {role.next_name}")
    return "\n".join(lines)


def _compliance_lines(w: StoredWorkout, c: Compliance | None) -> list[str]:
    if c is None or c.status is not Status.EVALUATED:
        return ["- conformité : non évaluable, avis sur la course entière"]
    out = [
        f"- conformité : {c.score_pct} % des blocs jugés respectés,"
        f" séance {'respectée' if c.respected else 'non respectée'}"
    ]
    for step, result in zip(flatten(w.blocks), c.steps, strict=True):
        what = KIND_WORDS.get(step.kind.value, step.kind.value)
        head = f"- bloc {result.index + 1} ({what}) : {VERDICT_WORDS[result.verdict]}"
        if result.measured is None:
            out.append(head)
        elif step.pace is not None:
            out.append(
                f"{head}, allure {_pace(result.measured)}, cible"
                f" {_pace(result.low)} à {_pace(result.high)}"
            )
        else:
            out.append(
                f"{head}, {result.measured} % du temps entre {result.low} et"
                f" {result.high} bpm"
            )
    return out


def prompt_text(inp: FeedbackInput, previous_errors: list[str]) -> str:
    parts = [facts_text(inp), ""]
    if inp.compliance is not None and inp.compliance.respected is False:
        parts.append(
            "La séance n'est pas respectée : le point à améliorer dit ce qui a"
            " manqué et comment faire mieux."
        )
    if inp.role is None:
        parts.append("Avis global : ne parle ni de rôle dans un plan ni d'objectif.")
    else:
        parts.append("Relie l'avis à la séance, au plan et à l'objectif.")
    if previous_errors:
        parts += ["", "Ta réponse précédente a été refusée :"]
        parts += [f"- {e}" for e in previous_errors]
        parts.append("Corrige ce point.")
    return "\n".join(parts)


@dataclass(frozen=True)
class Written:
    text: FeedbackText
    attempts: int


@dataclass(frozen=True)
class NotWritten:
    cause: FailureCause
    code: str
    attempts: int


def write_feedback(
    inp: FeedbackInput,
    llm: Llm,
    p: Parameters,
    log: Callable[[CallLog], None],
    monotonic: Callable[[], float] = time.monotonic,
) -> Written | NotWritten:
    start = monotonic()
    errors: list[str] = []
    attempt = 0
    for attempt in range(1, p.llm_attempts + 1):
        remaining = p.llm_feedback_cycle_s - (monotonic() - start)
        if remaining <= 0:
            return NotWritten(FailureCause.TECHNICAL, "TIMEOUT", attempt - 1)
        request = LlmRequest(
            usage="feedback",
            model=p.llm_feedback_model,
            effort=p.llm_feedback_effort,
            system=SYSTEM,
            prompt=prompt_text(inp, errors),
            schema=FEEDBACK_SCHEMA,
            timeout_s=remaining,
        )
        try:
            reply = llm.complete(request)
        except LlmUnavailable as error:
            log(call_log(request, attempt, None, error.code, p.eur_per_usd))
            return NotWritten(FailureCause.TECHNICAL, error.code, attempt)
        # The previous errors are given too: their numbers are facts.
        allowed = numbers("\n".join([facts_text(inp), *errors]))
        try:
            text = parse_feedback(reply.text, allowed)
        except RejectedOutput as rejected:
            log(
                call_log(
                    request, attempt, reply, rejected.code, p.eur_per_usd, str(rejected)
                )
            )
            errors = [str(rejected)]
            continue
        log(call_log(request, attempt, reply, "ok", p.eur_per_usd))
        return Written(text, attempt)
    return NotWritten(FailureCause.REJECTED, "REJECTED", attempt)


# --- The life of a Feedback (AD-21: en attente → en génération → prêt ou erreur) ---


def open_feedback(tx: Tx, athlete_id: UUID, icu_activity_id: str, clock: Clock) -> None:
    """Called by record_feeling, in its transaction (AD-23)."""
    tx.save_feedback(
        athlete_id,
        Feedback(
            icu_activity_id,
            FeedbackStatus.GENERATING,
            None,
            None,
            0,
            None,
            clock.now(),
        ),
    )


def start_feedback(
    store: Store, jobs: Jobs, athlete_id: UUID, icu_activity_id: str
) -> None:
    """Queues the job once the Feedback row is committed; its id is kept."""
    job_id = jobs.enqueue_feedback(athlete_id, icu_activity_id)
    with store.transaction() as tx:
        current = tx.feedback(athlete_id, icu_activity_id)
        if current is not None and current.status is FeedbackStatus.GENERATING:
            tx.save_feedback(athlete_id, replace(current, job_id=job_id))


def run_feedback(
    store: Store,
    facts: DecisionFacts,
    llm: Llm,
    clock: Clock,
    athlete_id: UUID,
    icu_activity_id: str,
    job_id: int | None = None,
    monotonic: Callable[[], float] = time.monotonic,
) -> Feedback | None:
    """The job. Any unexpected error ends the cycle as an « erreur d'analyse »."""
    try:
        return _run_feedback(
            store, facts, llm, clock, athlete_id, icu_activity_id, job_id, monotonic
        )
    except Exception:
        _end(store, clock, athlete_id, icu_activity_id, None, FailureCause.TECHNICAL)
        raise


def _run_feedback(
    store: Store,
    facts: DecisionFacts,
    llm: Llm,
    clock: Clock,
    athlete_id: UUID,
    icu_activity_id: str,
    job_id: int | None,
    monotonic: Callable[[], float],
) -> Feedback | None:
    with store.transaction() as tx:
        current = tx.feedback(athlete_id, icu_activity_id)
        if current is None or current.status is not FeedbackStatus.GENERATING:
            return current  # a retried job: already ended
        given = tx.feeling(athlete_id, icu_activity_id)
        assert given is not None, "a Feedback starts with its Ressenti"
        attachment = next(
            a
            for a in tx.attachments(athlete_id)
            if a.icu_activity_id == icu_activity_id
        )
        compliance = next(
            (
                c.result
                for c in tx.compliances(athlete_id)
                if c.icu_activity_id == icu_activity_id
            ),
            None,
        )
        workout = (
            tx.workout(attachment.workout_id)
            if attachment.status is AttachmentStatus.CONFIRMED
            and attachment.workout_id is not None
            else None
        )
        role = _role(tx, athlete_id, workout)
        parameter_set_id, p = current_parameters(tx, athlete_id, clock.now())
    run = facts.run(icu_activity_id)
    if run is None:
        return _end(
            store, clock, athlete_id, icu_activity_id, None, FailureCause.TECHNICAL
        )
    inp = FeedbackInput(run, given.value, compliance, workout, role)

    def log(call: CallLog) -> None:
        with store.transaction() as tx:
            tx.add_llm_call(
                athlete_id,
                LlmCallRecord(
                    usage=call.usage,
                    model=call.model,
                    effort=call.effort,
                    attempt=call.attempt,
                    input_tokens=call.input_tokens,
                    output_tokens=call.output_tokens,
                    cost_eur=round(call.cost_eur, 4),
                    duration_s=round(call.duration_s, 1),
                    outcome=call.outcome,
                    job_id=job_id,
                    created_at=clock.now(),
                ),
            )

    outcome = write_feedback(inp, llm, p, log, monotonic)
    if isinstance(outcome, Written):
        return _end(
            store,
            clock,
            athlete_id,
            icu_activity_id,
            outcome.text,
            None,
            parameter_set_id,
        )
    return _end(
        store, clock, athlete_id, icu_activity_id, None, outcome.cause, parameter_set_id
    )


def _role(tx: Tx, athlete_id: UUID, workout: StoredWorkout | None) -> PlanRole | None:
    if workout is None:
        return None
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    if not active or active[0].id != workout.plan_id:
        return None
    plan = active[0]
    goal = tx.goal(plan.goal_id)
    if goal is None:
        return None
    days = sorted(w.day for w in tx.workouts(plan.id))
    first = days[0] if days else workout.day
    after = sorted(
        (w for w in tx.workouts(plan.id) if w.day > workout.day),
        key=lambda w: w.day,
    )
    return PlanRole(
        week=(workout.day - _monday(first)).days // 7 + 1,
        weeks=(goal.goal.target_day - _monday(first)).days // 7 + 1,
        goal_distance_m=goal.goal.distance_m,
        goal_time_s=goal.goal.time_s,
        days_to_goal=(goal.goal.target_day - workout.day).days,
        next_name=str(after[0].snapshot.get("name", "")) if after else None,
    )


def _monday(day: date) -> date:
    return date.fromordinal(day.toordinal() - day.weekday())


def _end(
    store: Store,
    clock: Clock,
    athlete_id: UUID,
    icu_activity_id: str,
    text: FeedbackText | None,
    cause: FailureCause | None,
    parameter_set_id: UUID | None = None,
) -> Feedback | None:
    with store.transaction() as tx:
        current = tx.feedback(athlete_id, icu_activity_id)
        if current is None or current.status is not FeedbackStatus.GENERATING:
            return current
        ended = replace(
            current,
            status=FeedbackStatus.READY if text else FeedbackStatus.FAILED,
            text=text,
            failure_cause=cause,
            updated_at=clock.now(),
            parameter_set_id=parameter_set_id or current.parameter_set_id,
        )
        tx.save_feedback(athlete_id, ended)
    return ended


# --- What the screen reads, and the two actions of story 4.8 ---


class FeedbackError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class FeedbackView:
    status: FeedbackStatus
    text: FeedbackText | None
    failure_cause: FailureCause | None
    can_relaunch: bool


def feedback_view(
    store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID, icu_activity_id: str
) -> FeedbackView:
    """A Feedback whose job died without ending it becomes an « erreur d'analyse »:
    the screen never waits forever (AD-23)."""
    with store.transaction() as tx:
        current = _require(tx, athlete_id, icu_activity_id)
        relaunchable = _relaunchable(tx, athlete_id, current, clock)
    if current.status is FeedbackStatus.GENERATING:
        if current.job_id is None:
            start_feedback(store, jobs, athlete_id, icu_activity_id)
        else:
            state = jobs.state(current.job_id)
            if state is None or state.status in ("succeeded", "failed"):
                ended = _end(
                    store,
                    clock,
                    athlete_id,
                    icu_activity_id,
                    None,
                    FailureCause.TECHNICAL,
                )
                if ended is not None:
                    current = ended
    return FeedbackView(
        current.status,
        current.text,
        current.failure_cause,
        relaunchable
        and current.status in (FeedbackStatus.FAILED, FeedbackStatus.STOPPED),
    )


def relaunch_feedback(
    store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID, icu_activity_id: str
) -> None:
    """« Relancer »: a new cycle, counted, twice at most, with an active Plan (FR14)."""
    with store.transaction() as tx:
        current = _require(tx, athlete_id, icu_activity_id)
        if current.status is FeedbackStatus.GENERATING:
            return  # a double tap: the cycle runs
        if current.status is FeedbackStatus.READY or not _relaunchable(
            tx, athlete_id, current, clock
        ):
            raise FeedbackError(
                "RELAUNCH_REFUSED", "L'analyse ne peut plus être relancée."
            )
        tx.save_feedback(
            athlete_id,
            replace(
                current,
                status=FeedbackStatus.GENERATING,
                failure_cause=None,
                relaunch_count=current.relaunch_count + 1,
                job_id=None,
                updated_at=clock.now(),
            ),
        )
    start_feedback(store, jobs, athlete_id, icu_activity_id)


def stop_feedback(
    store: Store, clock: Clock, athlete_id: UUID, icu_activity_id: str
) -> None:
    """« Arrêter l'analyse »: avis indisponible."""
    with store.transaction() as tx:
        current = _require(tx, athlete_id, icu_activity_id)
        if current.status is not FeedbackStatus.FAILED:
            return
        tx.save_feedback(
            athlete_id,
            replace(current, status=FeedbackStatus.STOPPED, updated_at=clock.now()),
        )


def _require(tx: Tx, athlete_id: UUID, icu_activity_id: str) -> Feedback:
    current = tx.feedback(athlete_id, icu_activity_id)
    if current is None:
        if tx.feeling(athlete_id, icu_activity_id) is None:
            raise FeedbackError(
                "FEELING_REQUIRED", "Donne d'abord ton Ressenti sur cette Course."
            )
        raise FeedbackError("RUN_NOT_FOUND", "Course introuvable.")
    return current


def _relaunchable(tx: Tx, athlete_id: UUID, current: Feedback, clock: Clock) -> bool:
    _, p = current_parameters(tx, athlete_id, clock.now())
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    return bool(active) and current.relaunch_count < p.feedback_max_relaunches
