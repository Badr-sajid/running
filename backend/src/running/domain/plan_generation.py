"""From a validated skeleton to a candidate Plan, and its checks (AD-7, AD-9, AD-12).

The domain gives the LLM the Méthode, the guard limits and the intensity budget; it
resolves the Blocs the LLM wrote, then runs every guard. A violation is never shown:
it starts a new attempt.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from running.domain import recovery
from running.domain.guards import (
    SAFETY,
    DoneRun,
    Guard,
    PlannedSession,
    Preferences,
    Violation,
    check,
    sessions_per_week,
)
from running.domain.intensity import IntensityRef
from running.domain.llm_output import RejectedOutput, Skeleton
from running.domain.method import (
    MethodChoice,
    bands,
    light_week_rhythm,
)
from running.domain.recovery import Marks
from running.domain.session import (
    PURPOSES,
    InvalidSkeleton,
    PlannedBlock,
    SessionFormat,
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
    band_time,
    build,
    main_ref,
    main_volume,
    planned_distance_m,
    planned_duration_s,
    resolve,
)
from running.domain.taper import check_taper, taper_from

MIN_PLAN_WEEKS = 4


@dataclass(frozen=True)
class Goal:
    """The Objectif (FR-4): an Épreuve, run on its day, or a target date."""

    distance_m: int
    time_s: int
    target_day: date
    max_sessions_per_week: int
    secondary: tuple[str, ...] = ()
    race: bool = False  # an Épreuve: the code sets its Séance on the day (FR5, FR9)

    def first_possible_day(self, today: date) -> date:
        return today + timedelta(weeks=MIN_PLAN_WEEKS)


@dataclass(frozen=True)
class PreviousPlan:
    """What the next Plan starts from (story 5.6, FR3): the decision facts of the
    last Bilan. CTL is context only: no rule reads it (NFR10)."""

    first_day: date
    last_day: date
    provisional: bool  # the Plan still runs: a Bilan at today's date, not saved
    goal_distance_m: int
    goal_time_s: int
    chrono_s: int | None
    done_m: int
    planned_m: int
    sessions_done: int
    sessions_planned: int
    compliance_pct: int | None
    feelings: tuple[tuple[str, int], ...]
    ctl: tuple[float, float] | None = None


@dataclass(frozen=True)
class GenerationInput:
    today: date
    goal: Goal
    preferences: Preferences
    done: tuple[DoneRun, ...]
    settings: Settings  # pinned threshold, parameters, HR zones and race pace
    method: MethodChoice
    injuries_current: str = ""
    injuries_past: str = ""
    instructions: tuple[str, ...] = ()  # the Consignes of earlier refusals (FR-6)
    realistic_time_s: int | None = None  # when the chrono alert is active (AD-13)
    previous: PreviousPlan | None = None  # None: a first Plan (story 5.6)
    illness: str | None = None  # a « Malade » protocol in progress (story 6.5)
    revision: bool = False  # « Revoir le plan »: the rest of the current Plan (7.3)
    recovery: Marks | None = None  # Mode Reprise (story 7.6, AD-28)

    @property
    def short_revision(self) -> bool:
        """Under 4 weeks before the Objectif: safety caps and a short taper only,
        neither light week nor intensity band (story 7.3)."""
        return self.revision and (self.goal.target_day - self.today).days < 28

    @property
    def first_day(self) -> date:
        return self.today + timedelta(days=1)


@dataclass(frozen=True)
class BuiltSession:
    day: date
    kind: SessionType
    ref: IntensityRef
    volume: Volume
    blocks: tuple[PlannedBlock, ...]
    distance_m: int
    duration_s: int
    purpose: str
    justification: str | None
    format: SessionFormat = SessionFormat.CLASSIC


@dataclass(frozen=True)
class Candidate:
    rationale: str
    sessions: tuple[BuiltSession, ...]
    violations: tuple[Violation, ...] = field(default=())

    @property
    def safety_violations(self) -> tuple[Violation, ...]:
        return tuple(v for v in self.violations if v.guard in SAFETY)


def build_candidate(skeleton: Skeleton, inp: GenerationInput) -> Candidate:
    sessions = []
    for s in skeleton.sessions:
        try:
            blocks = resolve(s.kind, s.blocks, inp.settings)
            ref = main_ref(s.kind, blocks)
            volume = main_volume(s.kind, blocks, inp.settings)
        except InvalidSkeleton as error:
            raise RejectedOutput("BAD_STRUCTURE", f"{s.day} : {error}") from error
        sessions.append(
            BuiltSession(
                day=s.day,
                kind=s.kind,
                ref=ref,
                volume=volume,
                blocks=blocks,
                distance_m=planned_distance_m(blocks, inp.settings),
                duration_s=planned_duration_s(blocks, inp.settings),
                purpose=s.justification or PURPOSES[s.kind],
                justification=s.justification,
                format=s.format,
            )
        )
    if inp.goal.race:
        sessions.append(race_session(inp.goal, inp.settings))
    sessions.sort(key=lambda s: s.day)
    candidate = Candidate(skeleton.rationale, tuple(sessions))
    return Candidate(
        candidate.rationale, candidate.sessions, tuple(verify(candidate, inp))
    )


def race_session(goal: Goal, settings: Settings) -> BuiltSession:
    """The Épreuve: its distance at the race pace, on its day. Never from the LLM."""
    volume = Volume(goal.distance_m, VolumeUnit.METRES)
    blocks = build(SessionType.RACE, volume, IntensityRef.GOAL, settings)
    return BuiltSession(
        day=goal.target_day,
        kind=SessionType.RACE,
        ref=IntensityRef.GOAL,
        volume=volume,
        blocks=blocks,
        distance_m=planned_distance_m(blocks, settings),
        duration_s=planned_duration_s(blocks, settings),
        purpose=PURPOSES[SessionType.RACE],
        justification=None,
    )


def as_planned(sessions: Sequence[BuiltSession], settings: Settings):
    return [
        PlannedSession(
            day=s.day,
            kind=s.kind,
            distance_m=s.distance_m,
            duration_s=s.duration_s,
            intensity_s={
                ref.value: secs
                for ref, secs in band_time(s.kind, s.blocks, settings).items()
            },
        )
        for s in sessions
    ]


def verify(candidate: Candidate, inp: GenerationInput) -> list[Violation]:
    """Every guard, the Méthode's band and the light-week rhythm (stories 3.2, 3.3).

    The Épreuve escapes them all but one Séance a day (story 5.1)."""
    planned = as_planned(candidate.sessions, inp.settings)
    others = [s for s in planned if s.kind is not SessionType.RACE]
    p = inp.settings.parameters
    goal = inp.settings.goal
    race_day = inp.goal.target_day if inp.goal.race else None
    out = check(list(inp.done), planned, inp.preferences, p, race_day)
    if inp.recovery is not None:
        out = [v for v in out if not recovery.unreferenced(v)]
        out += recovery.check(inp.recovery, planned, p, inp.done)
    start = None
    if race_day is not None:
        start = taper_from(race_day, inp.goal.distance_m, p)
        out += check_taper(list(inp.done), planned, race_day, inp.goal.distance_m, p)
    if inp.recovery is None and inp.illness is None:
        # Badr's choice is a target (2026-12-31); Mode Reprise and « Malade » may
        # need fewer Séances, their own rules lead.
        out += sessions_per_week(
            list(inp.done),
            planned,
            inp.preferences,
            p,
            inp.first_day,
            inp.goal.target_day,
            race_day,
            start,
        )
    if inp.short_revision:
        return out + _after_target(candidate, inp)
    out += bands(
        others,
        inp.method.method,
        inp.settings.threshold_s_per_km,
        p,
        goal_pace=goal.middle if goal else None,
        taper_from=start,
    )
    building = [s for s in others if start is None or s.day < start]
    out += light_week_rhythm(list(inp.done), building, p)
    return out + _after_target(candidate, inp)


def _after_target(candidate: Candidate, inp: GenerationInput) -> list[Violation]:
    if any(s.day > inp.goal.target_day for s in candidate.sessions):
        return [
            Violation(
                Guard.RACE_DAY, "Séance après la date cible.", inp.goal.target_day
            )
        ]
    return []
