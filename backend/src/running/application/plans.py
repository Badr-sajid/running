"""Objectif, generation, review, refusal, acceptance, stop (FR-4 to FR-7, FR-24, AD-21).

A decision use case: it only reads DecisionFacts (AD-26). The LLM call runs outside
any transaction; every change of a Plan that touches intervals.icu writes its outbox
rows in the same transaction (AD-5).
"""

import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from uuid import UUID

from running.application.calendar_day import local_day, today
from running.application.parameters import current_parameters
from running.application.plan_generation import CallLog, Failed, generate
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.llm import Llm
from running.application.ports.store import Store, Tx
from running.application.review import ReviewError, previous_review
from running.domain.attachment import AttachmentStatus
from running.domain.guards import (
    GUARD_NAMES,
    SAFETY,
    DoneRun,
    PlannedSession,
    Preferences,
    check,
    light_weeks,
    monday,
    weekly_volumes,
)
from running.domain.hr_zones import to_five
from running.domain.intensity import (
    GenerationRefused,
    check_hr_zones,
    goal_pace,
)
from running.domain.method import choose
from running.domain.pace_threshold import (
    Effort,
    Origin,
    ThresholdStatus,
    ThresholdVersion,
    in_force,
)
from running.domain.parameters import Parameters
from running.domain.plan import (
    GoalRecord,
    LlmCallRecord,
    PlanRecord,
    PlanStatus,
    StoredWorkout,
    WorkoutStatus,
)
from running.domain.plan_generation import (
    MIN_PLAN_WEEKS,
    BuiltSession,
    GenerationInput,
    Goal,
    PreviousPlan,
    as_planned,
)
from running.domain.proposal import ProposalStatus
from running.domain.recovery import (
    Marks,
    factor_pct,
    marks_for,
    recent_break,
    recovery_end_on,
    slowed,
    unreferenced,
)
from running.domain.runner_profile import DAYS, RunnerProfile
from running.domain.runner_profile import check as check_profile
from running.domain.session import (
    SessionType,
    Settings,
    planned_distance_m,
    planned_duration_s,
    re_resolved,
    title,
)
from running.domain.stop import check_stop
from running.domain.taper import taper_from
from running.domain.vdot import ChronoCheck, check_chrono

logger = logging.getLogger(__name__)

STEPS = ("profile", "method", "guards")  # « Profil lu », « Méthode choisie »… (UX-DR16)
GENERATING = frozenset({PlanStatus.GENERATING})
OPEN = frozenset({PlanStatus.GENERATING, PlanStatus.PROPOSED, PlanStatus.ACTIVE})
LOST_AFTER = timedelta(minutes=1)  # a Plan still without its job: never queued
HISTORY_DAYS = 365  # runs read for the guards, the Méthode and the stop check
MAX_INSTRUCTION_LENGTH = 500


class PlanError(Exception):
    """`code` is the stable API error code; the message is shown as is."""

    def __init__(self, code: str, message: str = "", **detail: object) -> None:
        super().__init__(message or code)
        self.code = code
        self.message = message
        self.detail = detail


# --- Objectif (story 3.5) and chrono (story 3.6) ---


@dataclass(frozen=True)
class GoalInput:
    distance_m: int
    time_s: int
    target_day: date
    max_sessions_per_week: int
    secondary: tuple[str, ...] = ()
    race: bool = False  # an Épreuve; the screen proposes it first (story 5.1)
    # Taken from the Profil and written back to it when changed here (story 3.5).
    available_days: frozenset[str] | None = None
    long_run_day: str | None = None


@dataclass(frozen=True)
class GoalCreated:
    goal: GoalRecord
    profile_changed: bool


def _validated_profile(tx: Tx, athlete_id: UUID) -> RunnerProfile:
    profile = tx.profile(athlete_id)
    if profile is None:
        raise PlanError("PROFILE_NOT_VALIDATED", "Valide d'abord ton Profil coureur.")
    return profile


def create_goal(
    store: Store, clock: Clock, athlete_id: UUID, inp: GoalInput
) -> GoalCreated:
    if inp.distance_m <= 0 or inp.time_s <= 0:
        raise PlanError("GOAL_INVALID", "Distance et chrono doivent être positifs.")
    if not 1 <= inp.max_sessions_per_week <= 7:
        raise PlanError("GOAL_INVALID", "Entre 1 et 7 Séances par semaine.")
    with store.transaction() as tx:
        profile = _validated_profile(tx, athlete_id)
        day = today(tx, clock, athlete_id)
        goal = Goal(
            inp.distance_m,
            inp.time_s,
            inp.target_day,
            inp.max_sessions_per_week,
            tuple(s.strip() for s in inp.secondary if s.strip()),
            inp.race,
        )
        first = goal.first_possible_day(day)
        if goal.target_day < first:
            raise PlanError(
                "GOAL_TOO_SOON",
                f"Au moins {MIN_PLAN_WEEKS} semaines : première date possible le "
                f"{first:%d/%m/%Y}.",
                first_possible_day=first,
            )
        changed = replace(
            profile,
            available_days=inp.available_days or profile.available_days,
            long_run_day=inp.long_run_day or profile.long_run_day,
        )
        profile_changed = changed != profile
        if profile_changed:
            check_profile(changed)
            tx.save_profile(athlete_id, changed, clock.now())
        record = GoalRecord(uuid.uuid7(), goal, clock.now())
        tx.add_goal(athlete_id, record)
    return GoalCreated(record, profile_changed)


def local_today(store: Store, clock: Clock, athlete_id: UUID) -> date:
    with store.transaction() as tx:
        return today(tx, clock, athlete_id)


def first_possible_day(store: Store, clock: Clock, athlete_id: UUID) -> date:
    return local_today(store, clock, athlete_id) + timedelta(weeks=MIN_PLAN_WEEKS)


def _efforts(facts: DecisionFacts, day: date, p: Parameters) -> list[Effort]:
    """In real time only: a chrono is run on the road, never in GAP (AD-13)."""
    since = day - timedelta(days=p.chrono_record_days)
    return [
        Effort(e.day, e.distance_m, e.time_s, e.basis)
        for e in facts.best_efforts(since)
        if e.basis == "real"
    ]


def chrono_check(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    distance_m: int,
    time_s: int,
    target_day: date,
) -> ChronoCheck:
    with store.transaction() as tx:
        _, p = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
    return check_chrono(distance_m, time_s, day, target_day, _efforts(facts, day, p), p)


# --- Generation (stories 3.7, 3.8, 3.10) ---


def _done(
    facts: DecisionFacts, day: date, races: frozenset[tuple[date, int]] = frozenset()
) -> tuple[DoneRun, ...]:
    """The Courses run, for the guards: an Épreuve run is never a reference for the
    Séances after it (story 5.1). The stop check keeps it: it is a run."""
    since = day - timedelta(days=HISTORY_DAYS)
    return tuple(
        DoneRun(r.day, r.distance_m)
        for r in facts.runs(since)
        if r.day <= day and (r.day, r.distance_m) not in races
    )


def _since_comeback(plan: PlanRecord, done: tuple[DoneRun, ...]) -> tuple[DoneRun, ...]:
    """In Mode Reprise, the runs before the break never open the run cap (AD-28)."""
    if plan.recovery is None:
        return done
    return tuple(r for r in done if r.day >= plan.recovery.started_on)


def _races_run(tx: Tx, athlete_id: UUID) -> frozenset[tuple[date, int]]:
    """The Courses attached to an Épreuve."""
    out = set()
    for a in tx.attachments(athlete_id):
        if a.workout_id is None or a.status not in (
            AttachmentStatus.PROPOSED,
            AttachmentStatus.CONFIRMED,
        ):
            continue
        workout = tx.workout(a.workout_id)
        if workout is not None and workout.kind is SessionType.RACE:
            out.add((a.day, a.distance_m))
    return frozenset(out)


def _preferences(profile: RunnerProfile, goal: Goal) -> Preferences:
    return Preferences(
        available_days=frozenset(DAYS.index(d) for d in profile.available_days),
        long_run_day=DAYS.index(profile.long_run_day),
        unavailable=tuple((u.start_on, u.end_on) for u in profile.unavailabilities),
        max_sessions_per_week=goal.max_sessions_per_week,
    )


def request_generation(
    store: Store,
    facts: DecisionFacts,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    goal_id: UUID,
    instructions: tuple[str, ...] = (),
    replaces_id: UUID | None = None,
    revises_id: UUID | None = None,
) -> PlanRecord:
    """« Créer mon plan » or « Régénérer »: checks first, no LLM call on a refusal.
    With `revises_id`: a revision of the current Plan (story 7.3)."""
    with store.transaction() as tx:
        _validated_profile(tx, athlete_id)
        goal = tx.goal(goal_id)
        if goal is None:
            raise PlanError("GOAL_NOT_FOUND")
        running = tx.plans(athlete_id, GENERATING)
        if running:
            return running[0]  # one generation at a time
        parameter_set_id, p = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
        threshold = in_force(tx.thresholds(athlete_id), day)
    if threshold is None:
        raise PlanError("NO_THRESHOLD", "Confirme d'abord ton Seuil d'allure.")
    if revises_id is None and goal.goal.target_day < goal.goal.first_possible_day(day):
        first = goal.goal.first_possible_day(day)
        raise PlanError(
            "GOAL_TOO_SOON",
            f"La date cible est trop proche : première date possible le "
            f"{first:%d/%m/%Y}.",
            first_possible_day=first,
        )
    done = _done(facts, day)
    # tools/guards.py off: neither Mode Reprise nor the stop refusal.
    brk = recent_break((r.day for r in done), day, p) if p.comeback_rules else None
    marks: Marks | None = None
    recovery_threshold: ThresholdVersion | None = None
    kept = None
    revises_digest = None
    if revises_id is not None:
        from running.application.revision import digest  # revision uses plans

        with store.transaction() as tx:
            revised = tx.plan(revises_id)
            if revised is None or revised.status not in CURRENT:
                raise PlanError("PLAN_NOT_ACTIVE", "Aucun Plan en cours.")
            # Taken again for each generation: with the digest of the version it
            # replaces, a new one would be out of date from the start (FR6).
            revises_digest = digest(tx.workouts(revises_id), day)
        kept = revised.recovery
    if (
        kept is not None
        and p.comeback_rules
        and (brk is None or brk.last_run_before == kept.last_run_before)
    ):
        marks = kept  # a revision keeps the mode and its marks (AD-28)
    elif brk is not None:
        # Mode Reprise instead of the refusal of epic 3 (story 7.6, FR24).
        too_late(brk.days(day), goal.goal.target_day, day)
        marks = marks_for(brk, done, day + timedelta(days=1), p)
        pct = factor_pct(brk.days(day), p)
        recovery_threshold = ThresholdVersion(
            uuid.uuid7(),
            slowed(threshold.s_per_km, pct),
            Origin.RECOVERY,
            ThresholdStatus.ESTIMATED,
            f"Reprise après {brk.days(day)} jours sans courir : allures à {pct} % "
            "de ta vitesse d'avant.",
            day,
            None,
            None,
        )
    elif p.comeback_rules:
        stop = check_stop((r.day for r in done), day, p)
        if not stop.allowed:
            raise PlanError(
                "STOP_TOO_RECENT", stop.message or "", available_on=stop.available_on
            )
    # The next Plan starts from the last Bilan: a missing Ressenti waits (5.6).
    if revises_id is None:
        previous_review(store, facts, clock, athlete_id)
    zones = to_five(facts.hr_zone_bounds(), p.hr_zone_count)
    try:
        check_hr_zones(zones)
    except GenerationRefused as refused:
        raise PlanError(refused.code, str(refused)) from refused
    chrono = check_chrono(
        goal.goal.distance_m,
        goal.goal.time_s,
        day,
        goal.goal.target_day,
        _efforts(facts, day, p),
        p,
    )
    race_time = chrono.realistic_s if chrono.alert else goal.goal.time_s
    assert race_time is not None
    plan = PlanRecord(
        id=uuid.uuid7(),
        goal_id=goal.id,
        status=PlanStatus.GENERATING,
        version=1,
        pace_threshold_id=threshold.id,
        parameter_set_id=parameter_set_id,
        goal_pace=goal_pace(race_time, goal.goal.distance_m, p),
        hr_zones=zones.bounds,
        created_at=clock.now(),
        realistic_time_s=chrono.realistic_s if chrono.alert else None,
        instructions=instructions,
        replaces_id=replaces_id,
        revises_id=revises_id,
        revises_digest=revises_digest,
        recovery=marks,
    )
    if recovery_threshold is not None:
        plan = replace(plan, pace_threshold_id=recovery_threshold.id)
    with store.transaction() as tx:
        if tx.plans(athlete_id, GENERATING, for_update=True):
            # Another request won the race: return its Plan.
            return tx.plans(athlete_id, GENERATING)[0]
        if replaces_id is not None:
            previous = tx.plan(replaces_id)
            if previous is not None:
                plan = replace(plan, version=previous.version + 1)
        if recovery_threshold is not None:
            tx.add_threshold(
                athlete_id, recovery_threshold, parameter_set_id, clock.now()
            )
        tx.add_plan(athlete_id, plan)
    return _start(store, jobs, clock, athlete_id, plan.id)


def _start(
    store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID, plan_id: UUID
) -> PlanRecord:
    """Queues the generation once its Plan is committed; keeps the job's id. A job
    that cannot be queued fails the Plan: « Réessayer » is offered, nothing waits."""
    try:
        job_id = jobs.enqueue_generation(athlete_id, plan_id)
    except Exception:
        _interrupted(store, clock, plan_id)
        raise
    with store.transaction() as tx:
        # Read again under its lock: the worker may already have moved it on.
        plan = tx.plan(plan_id, for_update=True)
        assert plan is not None
        if plan.status is PlanStatus.GENERATING and plan.job_id is None:
            plan = replace(plan, job_id=job_id)
            tx.save_plan(plan)
    return plan


def _interrupted(store: Store, clock: Clock, plan_id: UUID) -> None:
    with store.transaction() as tx:
        plan = tx.plan(plan_id, for_update=True)
        if plan is not None and plan.status is PlanStatus.GENERATING:
            tx.save_plan(
                replace(
                    plan,
                    status=PlanStatus.FAILED,
                    error_code="ERROR",
                    error_message="Une erreur du serveur a interrompu la génération.",
                    ended_at=clock.now(),
                )
            )


def restart_lost_generation(
    store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID
) -> None:
    """The server stopped between the Plan and its job: queued again when the screen
    asks, instead of « en génération » for ever."""
    with store.transaction() as tx:
        lost = [
            p
            for p in tx.plans(athlete_id, GENERATING)
            if p.job_id is None and clock.now() - p.created_at > LOST_AFTER
        ]
    for plan in lost:
        _start(store, jobs, clock, athlete_id, plan.id)


def refuse(
    store: Store,
    facts: DecisionFacts,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    plan_id: UUID,
    instruction: str,
) -> PlanRecord:
    """« Régénérer » with a Consigne: the earlier Consignes are kept (FR-6)."""
    text = instruction.strip()
    if not text:
        raise PlanError("INSTRUCTION_EMPTY", "Écris ce qui ne va pas.")
    if len(text) > MAX_INSTRUCTION_LENGTH:
        raise PlanError("INSTRUCTION_TOO_LONG")
    with store.transaction() as tx:
        plan = tx.plan(plan_id)
    if plan is None or plan.status is not PlanStatus.PROPOSED:
        raise PlanError("PLAN_NOT_PROPOSED", "Ce Plan n'est plus proposé.")
    return request_generation(
        store,
        facts,
        jobs,
        clock,
        athlete_id,
        plan.goal_id,
        (*plan.instructions, text),
        plan.id,
        plan.revises_id,
    )


def regenerate(
    store: Store,
    facts: DecisionFacts,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    plan_id: UUID,
) -> PlanRecord:
    """« Réessayer » after a failure, or « Régénérer » on a Plan no longer up to date:
    same Objectif and Consignes."""
    with store.transaction() as tx:
        plan = tx.plan(plan_id)
    if plan is None:
        raise PlanError("PLAN_NOT_FOUND")
    if plan.status not in (PlanStatus.FAILED, PlanStatus.PROPOSED):
        raise PlanError("PLAN_NOT_PROPOSED", "Ce Plan ne peut plus être régénéré.")
    replaces = plan.id if plan.status is PlanStatus.PROPOSED else plan.replaces_id
    return request_generation(
        store,
        facts,
        jobs,
        clock,
        athlete_id,
        plan.goal_id,
        plan.instructions,
        replaces,
        plan.revises_id,
    )


def _settings(
    tx: Tx, athlete_id: UUID, plan: PlanRecord, threshold_id: UUID | None = None
) -> Settings:
    threshold = _threshold(tx, athlete_id, threshold_id or plan.pace_threshold_id)
    p = tx.parameters(plan.parameter_set_id)
    assert p is not None
    return Settings(
        threshold_s_per_km=threshold.s_per_km,
        parameters=p,
        hr_zones=to_five(plan.hr_zones, p.hr_zone_count),
        goal=plan.goal_pace,
    )


def _threshold(tx: Tx, athlete_id: UUID, threshold_id: UUID) -> ThresholdVersion:
    found = [v for v in tx.thresholds(athlete_id) if v.id == threshold_id]
    assert found, "a Plan always points to a threshold version"
    return found[0]


def _progress(
    store: Store,
    clock: Clock,
    athlete_id: UUID,
    plan: PlanRecord,
    step: str,
    job_id: int | None,
    error_code: str | None = None,
) -> PlanRecord:
    plan = replace(plan, step=step)
    with store.transaction() as tx:
        tx.save_plan(plan)
        if job_id is not None:
            tx.save_progress(
                job_id,
                athlete_id,
                "generate_plan",
                STEPS.index(step) + 1,
                len(STEPS),
                step,
                error_code,
                clock.now(),
            )
    return plan


def _workout(plan_id: UUID, s: BuiltSession, settings: Settings) -> StoredWorkout:
    return StoredWorkout(
        id=uuid.uuid7(),
        plan_id=plan_id,
        day=s.day,
        kind=s.kind,
        ref=s.ref,
        volume=s.volume,
        purpose=s.purpose,
        justification=s.justification,
        distance_m=s.distance_m,
        duration_s=s.duration_s,
        status=WorkoutStatus.PLANNED,
        blocks=s.blocks,
        snapshot={
            "name": title(s.kind, s.volume, s.blocks, s.format),
            "format": s.format.value,
            "threshold_s_per_km": settings.threshold_s_per_km,
        },
    )


FAILURE_MESSAGES = {
    "LLM_UNAVAILABLE": "Le service d'IA ne répond pas pour l'instant.",
    "TIMEOUT": "La génération a pris plus de 5 minutes.",
    "REJECTED": "L'IA n'a pas produit de Plan lisible en 3 tentatives.",
}


def run_generation(
    store: Store,
    facts: DecisionFacts,
    llm: Llm,
    clock: Clock,
    athlete_id: UUID,
    plan_id: UUID,
    job_id: int | None = None,
    monotonic: Callable[[], float] = time.monotonic,
) -> PlanRecord:
    """The generation job (AD-7): read, choose, ask the LLM, verify, propose. An
    unexpected error fails the Plan, so that « Réessayer » is offered and the next
    generation is not blocked behind it."""
    try:
        return _run_generation(
            store, facts, llm, clock, athlete_id, plan_id, job_id, monotonic
        )
    except Exception:
        _interrupted(store, clock, plan_id)
        raise


def _previous(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> PreviousPlan | None:
    try:
        bilan = previous_review(store, facts, clock, athlete_id)
    except ReviewError:
        # A Course arrived between the request and the job: its Ressenti is
        # asked on the next generation; this one cites no Bilan.
        return None
    if bilan is None:
        return None
    ctl = (
        (bilan.ctl_start, bilan.ctl_end)
        if bilan.ctl_start is not None and bilan.ctl_end is not None
        else None
    )
    return PreviousPlan(
        first_day=bilan.first_day,
        last_day=bilan.last_day,
        provisional=bilan.ended == "active",
        goal_distance_m=bilan.goal_distance_m,
        goal_time_s=bilan.goal_time_s,
        chrono_s=bilan.chrono_s,
        done_m=bilan.done_m,
        planned_m=bilan.planned_m,
        sessions_done=bilan.sessions_done,
        sessions_planned=bilan.sessions_planned,
        compliance_pct=bilan.compliance_pct,
        feelings=tuple(sorted(bilan.feelings.items())),
        ctl=ctl,
    )


def _run_generation(
    store: Store,
    facts: DecisionFacts,
    llm: Llm,
    clock: Clock,
    athlete_id: UUID,
    plan_id: UUID,
    job_id: int | None,
    monotonic: Callable[[], float],
) -> PlanRecord:
    with store.transaction() as tx:
        plan = tx.plan(plan_id)
        assert plan is not None
        if plan.status is not PlanStatus.GENERATING:
            return plan  # a retried job: already done
        if job_id is not None:
            plan = replace(plan, job_id=job_id)  # the request may not have kept it yet
        goal = tx.goal(plan.goal_id)
        profile = tx.profile(athlete_id)
        assert goal is not None and profile is not None
        settings = _settings(tx, athlete_id, plan)
        day = today(tx, clock, athlete_id)
        races = _races_run(tx, athlete_id)
        from running.application.disruption import illness  # disruption uses plans

        sick = illness(tx, clock, athlete_id, settings.parameters)
    done = _since_comeback(plan, _done(facts, day, races))
    plan = _progress(store, clock, athlete_id, plan, "profile", job_id)
    method = choose(list(done), day, settings.parameters)
    plan = replace(plan, method=method.method.value, method_reason=method.reason)
    plan = _progress(store, clock, athlete_id, plan, "method", job_id)
    inp = GenerationInput(
        today=day,
        goal=goal.goal,
        preferences=_preferences(profile, goal.goal),
        done=done,
        settings=settings,
        method=method,
        injuries_current=profile.injuries_current,
        injuries_past=profile.injuries_past,
        instructions=plan.instructions,
        realistic_time_s=plan.realistic_time_s,
        previous=None
        if plan.revises_id
        else _previous(store, facts, clock, athlete_id),
        illness=sick,
        revision=plan.revises_id is not None,
        recovery=plan.recovery,
    )

    def log(call: CallLog) -> None:
        if call.detail:  # why an attempt was refused: for the operator, never stored
            logger.info(
                "Plan, job %s, tentative %s refusée (%s) : %s",
                job_id,
                call.attempt,
                call.outcome,
                call.detail,
            )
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

    outcome = generate(inp, llm, log, monotonic)
    if isinstance(outcome, Failed):
        if outcome.code == "GUARD" and outcome.violations:
            first = outcome.violations[0]
            message = f"{GUARD_NAMES[first.guard]} : {first.message}"
            code = f"GUARD_{first.guard.value.upper()}"
        else:
            message = FAILURE_MESSAGES.get(outcome.code, outcome.message)
            code = outcome.code
        failed = replace(
            plan,
            status=PlanStatus.FAILED,
            error_code=code,
            error_message=message,
            ended_at=clock.now(),
        )
        with store.transaction() as tx:
            tx.save_plan(failed)
            if job_id is not None:
                tx.save_progress(
                    job_id,
                    athlete_id,
                    "generate_plan",
                    STEPS.index(plan.step or "method") + 1,
                    len(STEPS),
                    plan.step,
                    code,
                    clock.now(),
                )
        return failed
    candidate = outcome.candidate
    proposed = replace(
        plan,
        status=PlanStatus.PROPOSED,
        rationale=candidate.rationale,
        step="guards",
        proposed_at=clock.now(),
    )
    with store.transaction() as tx:
        if plan.revises_id is not None:
            revised = tx.plan(plan.revises_id, for_update=True)
            if revised is None or revised.status not in CURRENT:
                # Its Plan stopped during the generation: nothing to revise (AD-21).
                dropped = replace(
                    plan, status=PlanStatus.ABANDONED, ended_at=clock.now()
                )
                tx.save_plan(dropped)
                settle_recovery(tx, athlete_id, plan, ThresholdStatus.REJECTED, clock)
                return dropped
        # One proposed Plan at a time: the newest replaces the others (story 3.9).
        for old in tx.plans(
            athlete_id, frozenset({PlanStatus.PROPOSED}), for_update=True
        ):
            tx.save_plan(replace(old, status=PlanStatus.REPLACED, ended_at=clock.now()))
            settle_recovery(tx, athlete_id, old, ThresholdStatus.REJECTED, clock)
        tx.save_plan(proposed)
        tx.save_workouts(
            plan.id, [_workout(plan.id, s, settings) for s in candidate.sessions]
        )
        if job_id is not None:
            tx.save_progress(
                job_id,
                athlete_id,
                "generate_plan",
                len(STEPS),
                len(STEPS),
                "guards",
                None,
                clock.now(),
            )
    return proposed


# --- Review and staleness (stories 3.9, 3.11) ---


@dataclass(frozen=True)
class Staleness:
    code: str  # PAST_SESSION, SAFETY, STOP
    message: str


def staleness(
    tx: Tx,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    plan: PlanRecord,
    workouts: list[StoredWorkout],
) -> Staleness | None:
    """Why a proposed Plan is no longer up to date, if it is not (FR-6, UX-DR19)."""
    day = today(tx, clock, athlete_id)
    planned = [w for w in workouts if w.status is WorkoutStatus.PLANNED]
    if planned and planned[0].day <= day:
        return Staleness(
            "PAST_SESSION",
            "Sa première Séance est passée : le Plan n'est plus à jour.",
        )
    p = tx.parameters(plan.parameter_set_id)
    assert p is not None
    stop = check_stop((r.day for r in _done(facts, day)), day, p)
    if not stop.allowed and plan.recovery is None and p.comeback_rules:
        return Staleness("STOP", stop.message or "")
    done = _since_comeback(plan, _done(facts, day, _races_run(tx, athlete_id)))
    settings = _settings(tx, athlete_id, plan)
    sessions = [
        BuiltSession(
            w.day,
            w.kind,
            w.ref,
            w.volume,
            w.blocks,
            w.distance_m,
            w.duration_s,
            w.purpose,
            w.justification,
        )
        for w in planned
    ]
    profile = tx.profile(athlete_id)
    goal = tx.goal(plan.goal_id)
    assert profile is not None and goal is not None
    violations = check(
        list(done),
        as_planned(sessions, settings),
        _preferences(profile, goal.goal),
        p,
    )
    if plan.recovery is not None:
        # As at the generation: the first Séance has no run to refer to (AD-28).
        violations = [v for v in violations if not unreferenced(v)]
    safety = [v for v in violations if v.guard in SAFETY]
    if safety:
        return Staleness(
            "SAFETY",
            f"Tes dernières Courses changent la donne : {safety[0].message}",
        )
    return None


@dataclass(frozen=True)
class WeekView:
    monday: date
    distance_m: int
    duration_s: int
    light: bool  # the « allégée » marker (UX-DR18)
    workouts: list[StoredWorkout]
    taper: bool = False  # the « affûtage » marker (story 5.2)
    recovery: bool = False  # the « reprise » marker (story 7.6)


@dataclass(frozen=True)
class PlanDetail:
    plan: PlanRecord
    goal: GoalRecord
    workouts: list[StoredWorkout]
    weeks: list[WeekView]
    threshold_s_per_km: int
    parameters: Parameters
    stale: Staleness | None
    today: date
    # A revision (story 7.3): the Séances changed by the athlete it does not keep.
    not_kept: tuple[str, ...] = ()
    resuming: bool = False  # a revision of a Plan in pause: « Reprendre » (7.5)


def _weeks(
    workouts: list[StoredWorkout],
    done: tuple[DoneRun, ...],
    p: Parameters,
    goal: Goal | None = None,
    recovery_end: date | None = None,
) -> list[WeekView]:
    start = (
        taper_from(goal.target_day, goal.distance_m, p)
        if goal is not None and goal.race
        else None
    )
    planned = [w for w in workouts if w.status is not WorkoutStatus.CANCELLED]
    volumes = weekly_volumes(
        done,
        [PlannedSession(w.day, w.kind, w.distance_m, w.duration_s) for w in planned],
    )
    light = light_weeks(volumes, p)
    by: dict[date, list[StoredWorkout]] = {}
    for w in workouts:  # a cancelled Séance is listed with its word, not counted
        if w.snapshot.get("cancel_reason") != "revised":  # replaced: gone (FR18)
            by.setdefault(monday(w.day), []).append(w)
    return [
        WeekView(
            week,
            sum(w.distance_m for w in items if w.status is not WorkoutStatus.CANCELLED),
            sum(w.duration_s for w in items if w.status is not WorkoutStatus.CANCELLED),
            week in light and (start is None or week < start),
            items,
            start is not None and week >= start,
            recovery_end is not None and week < recovery_end,
        )
        for week, items in sorted(by.items())
    ]


def plan_detail(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    plan_id: UUID,
) -> PlanDetail:
    with store.transaction() as tx:
        plan = tx.plan(plan_id)
        if plan is None:
            raise PlanError("PLAN_NOT_FOUND")
        goal = tx.goal(plan.goal_id)
        assert goal is not None
        workouts = tx.workouts(plan.id)
        stale = (
            staleness(tx, facts, clock, athlete_id, plan, workouts)
            if plan.status is PlanStatus.PROPOSED
            else None
        )
        not_kept: tuple[str, ...] = ()
        resuming = False
        if plan.revises_id is not None:
            from running.application import revision  # revision uses plans

            if plan.status is PlanStatus.PROPOSED:
                stale = stale or revision.staleness(tx, athlete_id, plan)
            not_kept = tuple(revision.not_kept(tx, plan))
            revised = tx.plan(plan.revises_id)
            resuming = revised is not None and revised.status is PlanStatus.SUSPENDED
        threshold = _threshold(tx, athlete_id, plan.pace_threshold_id)
        p = tx.parameters(plan.parameter_set_id)
        assert p is not None
        day = today(tx, clock, athlete_id)
    weeks = _weeks(
        workouts,
        _done(facts, day),
        p,
        goal.goal,
        recovery_end_on(plan.recovery, p) if plan.recovery else None,
    )
    return PlanDetail(
        plan,
        goal,
        workouts,
        weeks,
        threshold.s_per_km,
        p,
        stale,
        day,
        not_kept,
        resuming,
    )


@dataclass(frozen=True)
class Overview:
    """The Accueil card of an active Plan (FR-20, story 3.13)."""

    plan: PlanRecord
    goal: GoalRecord
    today: date
    today_workout: StoredWorkout | None
    next_workout: StoredWorkout | None
    days_to_goal: int
    week_done: int = 0  # Séances réalisées this week (UX-DR29)
    week_total: int = 0  # Séances of this week, cancelled ones left out
    # The Épreuve is past and its run not here yet: « J'attends ta dernière course »
    awaiting_race: bool = False


def overview(store: Store, clock: Clock, athlete_id: UUID) -> Overview | None:
    with store.transaction() as tx:
        active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
        if not active:
            return None
        plan = active[0]
        goal = tx.goal(plan.goal_id)
        assert goal is not None
        workouts = [
            w for w in tx.workouts(plan.id) if w.status is not WorkoutStatus.CANCELLED
        ]
        day = today(tx, clock, athlete_id)
    return Overview(
        plan,
        goal,
        day,
        next((w for w in workouts if w.day == day), None),
        next((w for w in workouts if w.day > day), None),
        (goal.goal.target_day - day).days,
        *_week_progress(workouts, day),
        _awaiting_race(workouts, day),
    )


def _awaiting_race(workouts: list[StoredWorkout], day: date) -> bool:
    """Every day of the Plan is past but its Épreuve still waits for its run."""
    return any(
        w.kind is SessionType.RACE and w.status is WorkoutStatus.PLANNED and w.day < day
        for w in workouts
    ) and all(w.day < day for w in workouts)


def _week_progress(workouts: list[StoredWorkout], day: date) -> tuple[int, int]:
    """This week's Séances; before the Plan starts, its first week's."""
    week = monday(day)
    if not any(monday(w.day) == week for w in workouts):
        coming = [w.day for w in workouts if w.day > day]
        week = monday(min(coming)) if coming else week
    mine = [w for w in workouts if monday(w.day) == week]
    return sum(w.status is WorkoutStatus.DONE for w in mine), len(mine)


def workout_detail(
    store: Store, athlete_id: UUID, workout_id: UUID
) -> tuple[StoredWorkout, PlanRecord, int, Parameters]:
    """A Séance, its Plan, the threshold its paces come from and the parameters."""
    with store.transaction() as tx:
        workout = tx.workout(workout_id)
        if workout is None:
            raise PlanError("WORKOUT_NOT_FOUND")
        plan = tx.plan(workout.plan_id)
        assert plan is not None
        threshold = int(
            workout.snapshot.get("threshold_s_per_km")
            or _threshold(tx, athlete_id, plan.pace_threshold_id).s_per_km
        )
        p = tx.parameters(plan.parameter_set_id)
        assert p is not None
    return workout, plan, threshold, p


@dataclass(frozen=True)
class PlanState:
    """What the Accueil and the Plan hub show, decided by the server (AR38)."""

    generating: PlanRecord | None
    failed: PlanRecord | None  # the last generation, when it failed
    proposed: PlanRecord | None
    active: PlanRecord | None
    stopped: PlanRecord | None  # the last Plan stopped, when none is active
    goal: GoalRecord | None  # the latest Objectif
    suspended: PlanRecord | None = None  # « Plan en pause » (story 7.2)
    revision: PlanRecord | None = None  # of the current Plan (story 7.3)
    # Cancelled by the date of its Objectif while in pause (story 7.2, FR7).
    stopped_expired: bool = False


@dataclass(frozen=True)
class SuspensionView:
    reason: str
    since: date
    serious: bool
    target_day: date


def suspension(store: Store, athlete_id: UUID, plan_id: UUID) -> SuspensionView:
    """« Plan en pause » and why (story 7.2)."""
    from running.application import disruption  # disruption uses plans

    with store.transaction() as tx:
        why = disruption.suspension(tx, athlete_id, plan_id)
        plan = tx.plan(plan_id)
        assert why is not None and plan is not None
        goal = tx.goal(plan.goal_id)
        assert goal is not None
    return SuspensionView(why.reason, why.since, why.serious, goal.goal.target_day)


def plan_state(store: Store, athlete_id: UUID) -> PlanState:
    def first(*statuses: PlanStatus) -> PlanRecord | None:
        return next((p for p in mains if p.status in statuses), None)

    with store.transaction() as tx:
        newest = tx.plans(athlete_id, frozenset(PlanStatus))
        goal = tx.latest_goal(athlete_id)
        # A revision belongs to the current Plan: shown with it (story 7.3).
        mains = [p for p in newest if p.revises_id is None]
        latest = mains[0] if mains else None
        active = first(PlanStatus.ACTIVE)
        suspended = first(PlanStatus.SUSPENDED)
        stopped = first(PlanStatus.CANCELLED, PlanStatus.FINISHED)
        expired = False
        if stopped is not None and stopped.ended_at is not None:
            own = tx.goal(stopped.goal_id)
            expired = (
                stopped.status is PlanStatus.CANCELLED
                and own is not None
                and local_day(tx, athlete_id, stopped.ended_at) > own.goal.target_day
            )
        current = active or suspended
        revision = None
        if current is not None:
            from running.application import revision as revisions

            revision = revisions.pending(tx, athlete_id, current.id)
    return PlanState(
        revision=revision,
        suspended=suspended,
        stopped_expired=expired and current is None,
        generating=first(PlanStatus.GENERATING),
        failed=latest
        if latest is not None and latest.status is PlanStatus.FAILED
        else None,
        proposed=first(PlanStatus.PROPOSED),
        active=active,
        stopped=stopped if current is None else None,
        goal=goal,
    )


def abandon(store: Store, clock: Clock, athlete_id: UUID, plan_id: UUID) -> None:
    """« Abandonner ce plan »: the proposed Plan goes, the active one stays (FR-6)."""
    with store.transaction() as tx:
        plan = tx.plan(plan_id, for_update=True)
        if plan is None or plan.status is not PlanStatus.PROPOSED:
            raise PlanError("PLAN_NOT_PROPOSED", "Ce Plan n'est plus proposé.")
        tx.save_plan(replace(plan, status=PlanStatus.ABANDONED, ended_at=clock.now()))
        settle_recovery(tx, athlete_id, plan, ThresholdStatus.REJECTED, clock)


RECOVERY_WEEKS = 4


def too_late(break_days: int, target_day: date, day: date) -> None:
    """Under 4 weeks before the Objectif after a break of 14 days or more: no
    generation, the length of the break and the date instead (story 7.7, FR24)."""
    if (target_day - day).days >= RECOVERY_WEEKS * 7:
        return
    raise PlanError(
        "RECOVERY_TOO_LATE",
        f"{break_days} jours sans courir, et ton Objectif est le "
        f"{target_day:%d/%m/%Y} : moins de {RECOVERY_WEEKS} semaines pour reprendre, "
        "ce n'est plus raisonnable. Choisis un nouvel objectif, ou arrête le plan.",
        break_days=break_days,
        target_day=target_day,
    )


def settle_recovery(
    tx: Tx,
    athlete_id: UUID,
    plan: PlanRecord,
    status: ThresholdStatus,
    clock: Clock,
) -> None:
    """The reduced threshold of a Mode Reprise is confirmed with its Plan, and
    becomes the one in force; refused, it is rejected and the former stays (AD-28)."""
    pinned = next(
        (v for v in tx.thresholds(athlete_id) if v.id == plan.pace_threshold_id), None
    )
    if (
        pinned is None
        or pinned.origin is not Origin.RECOVERY
        or pinned.status is not ThresholdStatus.ESTIMATED
    ):
        return
    if status is ThresholdStatus.CONFIRMED:
        day = today(tx, clock, athlete_id)
        tx.set_threshold_status(pinned.id, status, day, clock.now())
    else:
        tx.set_threshold_status(pinned.id, status)


# --- Accept, replace, stop (stories 3.11, 3.12, 3.15) ---

# At most one: active, or suspended by « Blessé » (story 7.1).
CURRENT = frozenset({PlanStatus.ACTIVE, PlanStatus.SUSPENDED})


def _cancel_from(
    tx: Tx, athlete_id: UUID, plan: PlanRecord, first_day: date, at: datetime
) -> None:
    """Séances from `first_day` on are cancelled and removed from intervals.icu.
    The proposals on this Plan are moot (AD-21)."""
    for p in tx.proposals(athlete_id):
        if p.plan_id == plan.id:
            tx.save_proposal(athlete_id, replace(p, status=ProposalStatus.OBSOLETE))
    cancelled = [
        replace(
            w,
            status=WorkoutStatus.CANCELLED,
            snapshot={**w.snapshot, "cancel_reason": "plan_stopped"},
        )
        for w in tx.workouts(plan.id)
        if w.status is WorkoutStatus.PLANNED and w.day >= first_day
    ]
    tx.save_workouts(plan.id, cancelled)
    for w in cancelled:
        tx.enqueue_publication(athlete_id, w.id, "delete", at)


def accept(
    store: Store,
    facts: DecisionFacts,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    plan_id: UUID,
    replace_active: bool = False,
) -> PlanRecord:
    """« Valider le plan »: active if still up to date; the threshold and parameter
    versions stay pinned with it (FR-7, AR16). Two at once: one wins (AR21)."""
    with store.transaction() as tx:
        plan = tx.plan(plan_id, for_update=True)
        if plan is None or plan.status is not PlanStatus.PROPOSED:
            raise PlanError("PLAN_NOT_PROPOSED", "Ce Plan n'est plus proposé.")
        workouts = tx.workouts(plan.id)
        _recovery_still_possible(tx, clock, athlete_id, plan)
        stale = staleness(tx, facts, clock, athlete_id, plan, workouts)
        if plan.revises_id is not None:
            from running.application import revision  # revision uses plans

            stale = stale or revision.staleness(tx, athlete_id, plan)
            if stale is not None:
                raise PlanError("PLAN_STALE", stale.message, reason=stale.code)
            plan = revision.apply(tx, clock, athlete_id, plan, clock.now())
        elif stale is not None:
            raise PlanError("PLAN_STALE", stale.message, reason=stale.code)
        else:
            plan = _activate(tx, athlete_id, clock, plan, workouts, replace_active)
    jobs.request_publication(athlete_id)
    return plan


def _recovery_still_possible(
    tx: Tx, clock: Clock, athlete_id: UUID, plan: PlanRecord
) -> None:
    """A reprise proposed, then too late: refused with the same explanation (7.7)."""
    m = plan.recovery
    if m is None:
        return
    revised = tx.plan(plan.revises_id) if plan.revises_id else None
    if revised is not None and revised.recovery == m:
        return  # the mode was accepted already: a revision keeps it
    goal = tx.goal(plan.goal_id)
    assert goal is not None
    day = today(tx, clock, athlete_id)
    too_late((m.started_on - m.last_run_before).days, goal.goal.target_day, day)


def _activate(
    tx: Tx,
    athlete_id: UUID,
    clock: Clock,
    plan: PlanRecord,
    workouts: list[StoredWorkout],
    replace_active: bool,
) -> PlanRecord:
    """A new Plan: the current one is cancelled, or finished if it waited for its
    Épreuve (stories 3.12, 5.3)."""
    from running.application import revision  # revision uses plans

    active = tx.plans(athlete_id, CURRENT, for_update=True)
    day = today(tx, clock, athlete_id)
    if active and not replace_active:
        raise PlanError(
            "ACTIVE_PLAN_CONFIRM",
            "Ton Plan actuel sera terminé : il attend seulement la course de "
            "ton Épreuve."
            if _awaiting_race(tx.workouts(active[0].id), day)
            else "Ton Plan actuel sera annulé et ses Séances à venir retirées.",
        )
    now = clock.now()
    for old in active:
        revision.drop(tx, clock, athlete_id, old.id)
        old_workouts = tx.workouts(old.id)
        if _awaiting_race(old_workouts, day):
            # Its Épreuve is past: the old Plan went to its end (story 5.3).
            tx.save_workouts(
                old.id,
                [
                    replace(w, status=WorkoutStatus.MISSED)
                    for w in old_workouts
                    if w.kind is SessionType.RACE and w.status is WorkoutStatus.PLANNED
                ],
            )
            tx.save_plan(replace(old, status=PlanStatus.FINISHED, ended_at=now))
            continue
        _cancel_from(tx, athlete_id, old, day, now)  # today's too, as when stopped
        tx.save_plan(replace(old, status=PlanStatus.CANCELLED, ended_at=now))
    plan = replace(plan, status=PlanStatus.ACTIVE, activated_at=now)
    settle_recovery(tx, athlete_id, plan, ThresholdStatus.CONFIRMED, clock)
    tx.save_plan(plan)
    for w in workouts:
        if w.status is WorkoutStatus.PLANNED:
            tx.enqueue_publication(athlete_id, w.id, "upsert", now)
    return plan


def stop_plan(
    store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID, plan_id: UUID
) -> PlanRecord:
    """« Arrêter le plan »: the last runs are fetched first, then the Plan is
    cancelled; the deletions leave when intervals.icu answers (story 3.15)."""
    from running.application import revision  # revision uses plans

    jobs.request_sync(athlete_id)
    with store.transaction() as tx:
        plan = tx.plan(plan_id, for_update=True)
        if plan is None or plan.status not in CURRENT:
            raise PlanError("PLAN_NOT_ACTIVE", "Ce Plan n'est pas actif.")
        now = clock.now()
        _cancel_from(tx, athlete_id, plan, today(tx, clock, athlete_id), now)
        plan = replace(plan, status=PlanStatus.CANCELLED, ended_at=now)
        tx.save_plan(plan)
        revision.drop(tx, clock, athlete_id, plan.id)
    jobs.request_publication(athlete_id)
    return plan


# --- A corrected threshold (story 3.16) ---


def reresolve(
    tx: Tx, clock: Clock, athlete_id: UUID, threshold: ThresholdVersion
) -> bool:
    """New paces from the new threshold, without the LLM (FR-23, AR53): every Séance
    of a proposed Plan; from tomorrow on for the active Plan. Heart-rate targets and
    the race pace are pinned with the Plan and do not move. True if a publication is
    to be sent."""
    day = today(tx, clock, athlete_id)
    now = clock.now()
    publish = False
    for plan in tx.plans(
        athlete_id, frozenset({PlanStatus.PROPOSED, PlanStatus.ACTIVE}), for_update=True
    ):
        pin = _recovery_pin(tx, athlete_id, plan, threshold, day, now)
        settings = _settings(tx, athlete_id, plan, pin.id)
        first_day = day + timedelta(days=1)
        changed = []
        for w in tx.workouts(plan.id):
            if w.status is not WorkoutStatus.PLANNED:
                continue
            if plan.status is PlanStatus.ACTIVE and w.day < first_day:
                continue
            blocks = re_resolved(w.kind, w.blocks, settings)
            if blocks == w.blocks:
                continue
            changed.append(
                replace(
                    w,
                    blocks=blocks,
                    distance_m=planned_distance_m(blocks, settings),
                    duration_s=planned_duration_s(blocks, settings),
                    snapshot={
                        **w.snapshot,
                        "threshold_s_per_km": pin.s_per_km,
                    },
                )
            )
        tx.save_workouts(plan.id, changed)
        # The active Plan too: a later edit builds its Blocs at these paces (AD-27).
        tx.save_plan(replace(plan, pace_threshold_id=pin.id))
        if plan.status is PlanStatus.ACTIVE:
            for w in changed:
                tx.enqueue_publication(athlete_id, w.id, "upsert", now)
            publish = publish or bool(changed)
    return publish


def _recovery_pin(
    tx: Tx,
    athlete_id: UUID,
    plan: PlanRecord,
    threshold: ThresholdVersion,
    day: date,
    now: datetime,
) -> ThresholdVersion:
    """A threshold corrected while a Mode Reprise waits: the proposal takes the value
    entered times the factor, in a new `recovery` version (AD-27, AD-28)."""
    if plan.status is not PlanStatus.PROPOSED or plan.recovery is None:
        return threshold
    m = plan.recovery
    p = tx.parameters(plan.parameter_set_id)
    assert p is not None
    pct = factor_pct((m.started_on - m.last_run_before).days, p)
    pin = ThresholdVersion(
        uuid.uuid7(),
        slowed(threshold.s_per_km, pct),
        Origin.RECOVERY,
        ThresholdStatus.ESTIMATED,
        f"Reprise : ton seuil corrigé, à {pct} % de sa vitesse.",
        day,
        None,
        None,
    )
    tx.add_threshold(athlete_id, pin, plan.parameter_set_id, now)
    return pin


# --- Cancel one Séance (story 4.11) ---


def cancellable(tx: Tx, clock: Clock, athlete_id: UUID, workout: StoredWorkout) -> bool:
    """A Séance to come, of the active Plan, that no run holds (FR17)."""
    plan = tx.plan(workout.plan_id)
    if plan is None or plan.status is not PlanStatus.ACTIVE:
        return False
    if workout.status is not WorkoutStatus.PLANNED:
        return False
    if workout.kind is SessionType.RACE:  # only with its Plan (story 5.1)
        return False
    if workout.day < today(tx, clock, athlete_id):
        return False
    return not any(
        a.workout_id == workout.id
        and a.status in (AttachmentStatus.PROPOSED, AttachmentStatus.CONFIRMED)
        for a in tx.attachments(athlete_id)
    )


def cancel_workout(
    store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID, workout_id: UUID
) -> StoredWorkout:
    """« Annuler la séance »: cancelled with its reason, removed from intervals.icu.
    A run that arrived for it in the meantime wins: the cancellation is refused."""
    with store.transaction() as tx:
        # Read under the Plan lock (AD-4): the attachment cannot cross it.
        tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        workout = tx.workout(workout_id)
        if workout is None:
            raise PlanError("WORKOUT_NOT_FOUND", "Séance introuvable.")
        if workout.status is WorkoutStatus.CANCELLED:
            return workout  # a double tap
        if not cancellable(tx, clock, athlete_id, workout):
            raise PlanError(
                "WORKOUT_NOT_CANCELLABLE",
                "Cette Séance ne peut plus être annulée : une Course lui est "
                "peut-être déjà rattachée.",
            )
        cancelled = replace(
            workout,
            status=WorkoutStatus.CANCELLED,
            snapshot={**workout.snapshot, "cancel_reason": "athlete"},
        )
        tx.save_workouts(workout.plan_id, [cancelled])
        tx.enqueue_publication(athlete_id, workout.id, "delete", clock.now())
    jobs.request_publication(athlete_id)
    return cancelled


def can_cancel(
    store: Store, clock: Clock, athlete_id: UUID, workout: StoredWorkout
) -> bool:
    with store.transaction() as tx:
        return cancellable(tx, clock, athlete_id, workout)
