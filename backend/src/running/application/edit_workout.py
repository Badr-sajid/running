"""Edit one Séance by hand (epic 6): move it (story 6.1), change its type, volume
or intensity (story 6.2).

A decision use case: it reads DecisionFacts only (AD-26). The same guards as the
generation judge the edit; only the new violations count. A safety cap crossed
blocks it, a weekly volume crossed warns, a day off the athlete's habits informs.
The Profil never changes.
"""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from running.application.calendar_day import today
from running.application.plans import (
    PlanError,
    _done,
    _preferences,
    _races_run,
    _settings,
    cancellable,
)
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.store import Store, Tx
from running.domain.compliance import flatten
from running.domain.guards import (
    Guard,
    PlannedSession,
    Preferences,
    Violation,
    check,
    monday,
)
from running.domain.intensity import IntensityRef
from running.domain.parameters import Parameters
from running.domain.plan import PlanStatus, StoredWorkout, WorkoutStatus
from running.domain.recovery import recovery_end_on, unreferenced
from running.domain.session import (
    ALLOWED_REFS,
    PURPOSES,
    InvalidSkeleton,
    PlannedRepeat,
    PlannedStep,
    SessionFormat,
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
    build,
    main_volume,
    planned_distance_m,
    planned_duration_s,
    rescale,
    title,
    with_ref,
)
from running.domain.workout import StepKind

BLOCKING = frozenset({Guard.RUN_CAP})  # a safety cap: « Enregistrer » is disabled
WARNING = frozenset({Guard.WEEKLY_VOLUME})  # warns, never blocks (FR22)
TAKEN = frozenset({WorkoutStatus.PLANNED, WorkoutStatus.DONE})

State = Literal["current", "possible", "disabled"]


@dataclass(frozen=True)
class Judged:
    """What the guards say of the Plan with one Séance changed."""

    blocking: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    infos: tuple[str, ...] = ()


@dataclass(frozen=True)
class DayOption:
    day: date
    state: State
    reason: str | None = None  # why it is greyed
    judged: Judged = Judged()


@dataclass(frozen=True)
class MoveOptions:
    week: date  # its Monday
    previous_week: date | None
    next_week: date | None
    days: tuple[DayOption, ...]


@dataclass(frozen=True)
class Context:
    """The active Plan as the guards see it."""

    workout: StoredWorkout
    workouts: list[StoredWorkout]
    today: date
    target_day: date
    race_day: date | None
    prefs: Preferences
    p: Parameters
    settings: Settings
    recovery_end: date | None = None  # Mode Reprise: no race pace before (AD-28)


def _context(
    tx: Tx, clock: Clock, athlete_id: UUID, workout_id: UUID
) -> tuple[Context, frozenset[tuple[date, int]]]:
    workout = tx.workout(workout_id)
    if workout is None:
        raise PlanError("WORKOUT_NOT_FOUND", "Séance introuvable.")
    if not cancellable(tx, clock, athlete_id, workout):
        raise PlanError(
            "WORKOUT_NOT_EDITABLE",
            "Cette Séance ne se modifie plus : elle est passée, rattachée à une "
            "Course, ou c'est ton Épreuve.",
        )
    plan = tx.plan(workout.plan_id)
    assert plan is not None
    goal = tx.goal(plan.goal_id)
    profile = tx.profile(athlete_id)
    p = tx.parameters(plan.parameter_set_id)
    assert goal is not None and profile is not None and p is not None
    context = Context(
        workout=workout,
        workouts=tx.workouts(plan.id),
        today=today(tx, clock, athlete_id),
        target_day=goal.goal.target_day,
        race_day=goal.goal.target_day if goal.goal.race else None,
        prefs=_preferences(profile, goal.goal),
        p=p,
        settings=_settings(tx, athlete_id, plan),
        recovery_end=recovery_end_on(plan.recovery, p) if plan.recovery else None,
    )
    return context, _races_run(tx, athlete_id)


def _sessions(c: Context, changed: StoredWorkout | None = None) -> list[PlannedSession]:
    out = []
    for w in c.workouts:
        if changed is not None and w.id == changed.id:
            w = changed
        if w.status is WorkoutStatus.PLANNED and w.day >= c.today:
            out.append(PlannedSession(w.day, w.kind, w.distance_m, w.duration_s))
    return out


def judge(c: Context, done, changed: StoredWorkout) -> Judged:
    """The violations the change adds: the ones already there are not its doing."""

    def key(v: Violation) -> tuple[Guard, date | None]:
        return (v.guard, v.day)

    before = {key(v) for v in check(done, _sessions(c), c.prefs, c.p, c.race_day)}
    added = [
        v
        for v in check(done, _sessions(c, changed), c.prefs, c.p, c.race_day)
        if key(v) not in before
        # Mode Reprise: the first Séance has no run to refer to, on any day (AD-28).
        and not (c.recovery_end is not None and unreferenced(v))
    ]
    early = race_pace_too_early(c, changed)
    return Judged(
        blocking=tuple(v.message for v in added if v.guard in BLOCKING) + early,
        warnings=tuple(v.message for v in added if v.guard in WARNING),
        infos=tuple(v.message for v in added if v.guard not in BLOCKING | WARNING),
    )


def race_pace_too_early(c: Context, changed: StoredWorkout) -> tuple[str, ...]:
    """In Mode Reprise, a Séance with race pace cannot come before the estimated end
    of the mode; the Épreuve keeps it (story 7.6, AD-12)."""
    if (
        c.recovery_end is None
        or changed.kind is SessionType.RACE
        or changed.day >= c.recovery_end
        or not any(s.ref is IntensityRef.GOAL for s in flatten(changed.blocks))
    ):
        return ()
    return (f"Reprise : pas d'allure de course avant le {c.recovery_end:%d/%m}.",)


def _greyed(c: Context, day: date) -> str | None:
    if day < c.today:
        return "Jour passé"
    if day == c.today:
        return "Aujourd'hui"
    if day >= c.target_day:
        return "Date de l'Objectif" if day == c.target_day else "Après l'Objectif"
    if any(
        w.day == day and w.id != c.workout.id and w.status in TAKEN for w in c.workouts
    ):
        return "Déjà une Séance"
    return None


def _option(c: Context, done, day: date) -> DayOption:
    if day == c.workout.day:
        return DayOption(day, "current")
    reason = _greyed(c, day)
    if reason is not None:
        return DayOption(day, "disabled", reason)
    return DayOption(
        day, "possible", judged=judge(c, done, replace(c.workout, day=day))
    )


def move_options(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    workout_id: UUID,
    week: date | None = None,
) -> MoveOptions:
    """The days of one week for « Déplacer », each judged by the server (UX-DR23)."""
    with store.transaction() as tx:
        c, races = _context(tx, clock, athlete_id, workout_id)
    done = _done(facts, c.today, races)
    first = monday(c.today)
    last = monday(c.target_day - timedelta(days=1))
    shown = min(max(monday(week or c.workout.day), first), last)
    return MoveOptions(
        week=shown,
        previous_week=shown - timedelta(weeks=1) if shown > first else None,
        next_week=shown + timedelta(weeks=1) if shown < last else None,
        days=tuple(_option(c, done, shown + timedelta(days=i)) for i in range(7)),
    )


def _edited(w: StoredWorkout, **changes: object) -> StoredWorkout:
    """An edit by the athlete, counted apart from the Ajustements (SM-C1)."""
    edits = int(str(w.snapshot.get("athlete_edits", 0)))
    return replace(w, **changes, snapshot={**w.snapshot, "athlete_edits": edits + 1})  # type: ignore[arg-type]


def move_workout(
    store: Store,
    facts: DecisionFacts,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    workout_id: UUID,
    day: date,
) -> tuple[StoredWorkout, Judged]:
    """« Enregistrer »: judged again under the Plan lock, then republished: the
    upsert by external_id moves the event, without a duplicate."""
    with store.transaction() as tx:
        tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        c, races = _context(tx, clock, athlete_id, workout_id)
        if day == c.workout.day:
            return c.workout, Judged()
        reason = _greyed(c, day)
        if reason is not None:
            raise PlanError("MOVE_REFUSED", f"{reason} : choisis un autre jour.")
        moved = replace(c.workout, day=day)
        judged = judge(c, _done(facts, c.today, races), moved)
        if judged.blocking:
            raise PlanError("MOVE_REFUSED", judged.blocking[0])
        moved = _edited(c.workout, day=day)
        tx.save_workouts(moved.plan_id, [moved])
        tx.enqueue_publication(athlete_id, moved.id, "upsert", clock.now())
    jobs.request_publication(athlete_id)
    return moved, judged


def editable(store: Store, clock: Clock, athlete_id: UUID, w: StoredWorkout) -> bool:
    if w.kind is SessionType.RACE:
        return False
    with store.transaction() as tx:
        return cancellable(tx, clock, athlete_id, w)


# --- Modifier à la main (story 6.2) ---

EDITABLE_KINDS = tuple(k for k in SessionType if k is not SessionType.RACE)
MAX_VOLUME = {VolumeUnit.METRES: 60000, VolumeUnit.SECONDS: 6 * 3600}


@dataclass(frozen=True)
class Edit:
    kind: SessionType
    ref: IntensityRef
    volume: Volume


@dataclass(frozen=True)
class EditOptions:
    """The named intensities of each type, with the target each one gives (FR22):
    never a free value."""

    current: Edit
    targets: dict[SessionType, dict[IntensityRef, PlannedStep]]
    threshold_s_per_km: int
    p: Parameters


def _main_step(blocks) -> PlannedStep:
    for b in blocks:
        steps = b.steps if isinstance(b, PlannedRepeat) else (b,)
        for s in steps:
            if s.kind is StepKind.ACTIVE:
                return s
    raise AssertionError("a Séance always has an active step")


def edit_options(
    store: Store, clock: Clock, athlete_id: UUID, workout_id: UUID
) -> EditOptions:
    with store.transaction() as tx:
        c, _ = _context(tx, clock, athlete_id, workout_id)
    one_km = Volume(1000, VolumeUnit.METRES)
    targets = {
        kind: {
            ref: _main_step(build(kind, one_km, ref, c.settings))
            for ref in sorted(ALLOWED_REFS[kind], key=lambda r: r.value)
        }
        for kind in EDITABLE_KINDS
    }
    w = c.workout
    return EditOptions(
        Edit(w.kind, w.ref, w.volume), targets, c.settings.threshold_s_per_km, c.p
    )


def _rebuilt(c: Context, edit: Edit) -> StoredWorkout:
    w = c.workout
    if (
        edit.kind is SessionType.RACE
        or edit.volume.amount > MAX_VOLUME[edit.volume.unit]
    ):
        raise PlanError("EDIT_INVALID", "Cette modification n'est pas possible.")
    try:
        if edit.kind is w.kind:
            # Without the AI, the structure it wrote stays: only its work changes.
            blocks = w.blocks
            if edit.ref is not w.ref:
                blocks = with_ref(w.kind, blocks, edit.ref, c.settings)
            if edit.volume != w.volume:
                blocks = rescale(w.kind, blocks, edit.volume, c.settings)
        else:
            blocks = build(edit.kind, edit.volume, edit.ref, c.settings)
    except InvalidSkeleton as refused:
        raise PlanError(
            "EDIT_INVALID", "Choisis une intensité de la liste pour ce type."
        ) from refused
    kind_changed = edit.kind is not w.kind
    # A type built by the code has the plain structure: no format any more.
    fmt = SessionFormat.CLASSIC if kind_changed else w.format
    volume = main_volume(edit.kind, blocks, c.settings)
    return replace(
        w,
        kind=edit.kind,
        ref=edit.ref,
        volume=volume,
        blocks=blocks,
        distance_m=planned_distance_m(blocks, c.settings),
        duration_s=planned_duration_s(blocks, c.settings),
        # The purpose follows the new type; the LLM's reason no longer holds.
        purpose=PURPOSES[edit.kind] if kind_changed else w.purpose,
        justification=None if kind_changed else w.justification,
        snapshot={
            **w.snapshot,
            "name": title(edit.kind, volume, blocks, fmt),
            "format": fmt.value,
        },
    )


def _lightened_until(c: Context) -> date | None:
    """A Séance lightened for overload is not made heavier before 7 days (FR22).
    Only the lightening writes `adjusted_on`: a later change does not lift it."""
    w = c.workout
    if "adjusted_on" not in w.snapshot:
        return None
    until = date.fromisoformat(str(w.snapshot["adjusted_on"])) + timedelta(
        days=c.p.overload_light_days
    )
    return until if c.today < until else None


def too_heavy(c: Context, edited: StoredWorkout) -> tuple[str, ...]:
    """By hand or asked to the AI (AD-12): longer, or harder than Z1."""
    until = _lightened_until(c)
    w = c.workout
    harder = edited.ref is not IntensityRef.Z1 and (
        edited.kind is not w.kind or edited.ref is not w.ref
    )
    if until is None or not (edited.distance_m > w.distance_m or harder):
        return ()
    return (
        "Séance allégée pour récupérer : tu pourras l'augmenter à partir "
        f"du {until:%d/%m}.",
    )


def _judge_edit(c: Context, done, edited: StoredWorkout) -> Judged:
    judged = judge(c, done, edited)
    if edited.distance_m <= c.workout.distance_m and judged.blocking:
        # A lower distance is never refused: what it changes is only said.
        judged = replace(
            judged, blocking=(), warnings=judged.warnings + judged.blocking
        )
    return replace(judged, blocking=judged.blocking + too_heavy(c, edited))


def preview_edit(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    workout_id: UUID,
    edit: Edit,
) -> tuple[StoredWorkout, Judged]:
    """Judged live, as the athlete types: nothing is saved."""
    with store.transaction() as tx:
        c, races = _context(tx, clock, athlete_id, workout_id)
    edited = _rebuilt(c, edit)
    return edited, _judge_edit(c, _done(facts, c.today, races), edited)


def save_edit(
    store: Store,
    facts: DecisionFacts,
    jobs: Jobs,
    clock: Clock,
    athlete_id: UUID,
    workout_id: UUID,
    edit: Edit,
) -> tuple[StoredWorkout, Judged]:
    """« Enregistrer »: the guards run again on the Plan as it is now, under its
    lock; nothing is saved if a safety cap is crossed (AD-4)."""
    with store.transaction() as tx:
        tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}), for_update=True)
        c, races = _context(tx, clock, athlete_id, workout_id)
        edited = _rebuilt(c, edit)
        judged = _judge_edit(c, _done(facts, c.today, races), edited)
        if judged.blocking:
            raise PlanError("EDIT_REFUSED", judged.blocking[0])
        edited = _edited(edited)
        tx.save_workouts(edited.plan_id, [edited])
        tx.enqueue_publication(athlete_id, edited.id, "upsert", clock.now())
    jobs.request_publication(athlete_id)
    return edited, judged
