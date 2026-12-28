"""The run screen (stories 4.4 to 4.6): Conformité, « Tes données », État du jour.

Shown only after the Ressenti (AD-23). Reads the descriptive facts for the context
line, never to decide anything (AD-26)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from running.application.feelings import FeelingError
from running.application.ports.facts import DecisionFacts, DescriptiveFacts
from running.application.ports.store import Store
from running.domain.attachment import AttachmentStatus
from running.domain.compliance import (
    Code,
    Compliance,
    RunLap,
    Status,
    StepResult,
    drift_on_last_third,
    flatten,
)
from running.domain.feeling import Feeling
from running.domain.figures import Figure, RunFacts, figures
from running.domain.matrix import StateOfDay, state_of_day
from running.domain.run_chart import Chart, chart
from running.domain.session import PlannedStep, SessionType
from running.domain.workout import StepKind

INTERVALS_ACTIVITY_URL = "https://intervals.icu/activities/{}"
REASONS = {
    Code.LAP_MISMATCH: "Les tours de la montre ne suivent pas les Blocs :"
    " analyse globale de la course.",
    Code.UNPLANNED: "Course libre : pas de Séance à comparer.",
    Code.NO_JUDGED_STEP: "Blocs trop courts pour juger la fréquence cardiaque :"
    " analyse globale de la course.",
}


@dataclass(frozen=True)
class BlockLine:
    step: StepResult
    kind: StepKind
    drift: bool  # HR above the range in the last third only: normal on a long run


@dataclass(frozen=True)
class RunDetail:
    icu_activity_id: str
    started_at: datetime
    workout_id: UUID | None
    workout_name: str | None  # None for a Course libre
    session_type: SessionType | None
    feeling: Feeling
    compliance: Compliance | None
    blocks: list[BlockLine]
    global_reason: str | None  # why no Bloc-by-Bloc verdict
    temperature_c: float | None
    raw_pace: bool
    figures: list[Figure]
    state: StateOfDay
    intervals_url: str
    chart: Chart


def run_detail(
    store: Store,
    facts: DecisionFacts,
    descriptive: DescriptiveFacts,
    athlete_id: UUID,
    icu_activity_id: str,
) -> RunDetail:
    with store.transaction() as tx:
        attachment = next(
            (
                a
                for a in tx.attachments(athlete_id)
                if a.icu_activity_id == icu_activity_id
            ),
            None,
        )
        if attachment is None:
            raise FeelingError("RUN_NOT_FOUND", "Course introuvable.")
        given = tx.feeling(athlete_id, icu_activity_id)
        if given is None or attachment.status is AttachmentStatus.PROPOSED:
            raise FeelingError(
                "FEELING_REQUIRED", "Donne d'abord ton Ressenti sur cette Course."
            )
        stored = next(
            (
                c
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
    run = facts.run(icu_activity_id)
    if run is None:
        raise FeelingError("RUN_NOT_FOUND", "Course introuvable.")
    laps = facts.laps(icu_activity_id) if workout is not None else []
    compliance = stored.result if stored is not None else None
    blocks = (
        _lines(flatten(workout.blocks), laps, compliance)
        if workout is not None and compliance is not None
        else []
    )
    return RunDetail(
        icu_activity_id=icu_activity_id,
        started_at=run.started_at,
        workout_id=workout.id if workout else None,
        workout_name=str(workout.snapshot.get("name", "")) if workout else None,
        session_type=workout.kind if workout else None,
        feeling=given.value,
        compliance=compliance,
        blocks=blocks,
        global_reason=REASONS.get(compliance.code)
        if compliance is not None and compliance.code is not None
        else None,
        temperature_c=descriptive.temperature_c(icu_activity_id),
        raw_pace=run.gap_s_per_km is None
        or (compliance is not None and compliance.raw_pace),
        figures=figures(
            workout.kind if workout else None,
            workout.blocks if workout else (),
            laps,
            RunFacts(
                run.distance_m, run.moving_time_s, run.average_hr, run.gap_s_per_km
            ),
            compliance,
        ),
        state=state_of_day(given.value, compliance),
        intervals_url=INTERVALS_ACTIVITY_URL.format(icu_activity_id),
        chart=chart(
            workout.kind if workout else None,
            workout.blocks if workout else (),
            compliance,
            facts.series(icu_activity_id),
        ),
    )


def _lines(
    steps: list[PlannedStep], laps: list[RunLap], compliance: Compliance
) -> list[BlockLine]:
    if compliance.status is not Status.EVALUATED and not compliance.steps:
        return []
    return [
        BlockLine(
            result,
            step.kind,
            step.hr is not None
            and len(laps) == len(steps)
            and drift_on_last_third(laps[result.index], result.high),
        )
        for step, result in zip(steps, compliance.steps, strict=True)
    ]


def run_of_workout(store: Store, athlete_id: UUID, workout_id: UUID) -> str | None:
    """The run that made this Séance réalisée, if any."""
    with store.transaction() as tx:
        return next(
            (
                a.icu_activity_id
                for a in tx.attachments(athlete_id)
                if a.workout_id == workout_id and a.status is AttachmentStatus.CONFIRMED
            ),
            None,
        )
