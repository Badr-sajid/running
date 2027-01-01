"""« Tes données » (FR14, UX-DR35): one main figure and two secondary ones, by type.

Computed from the run's facts only (NFR3). A trend that cannot be computed (story
4.18) gives way to the average pace. Power, VO2max and HRV are never read (NFR10)."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from running.domain.compliance import Compliance, RunLap, Status, flatten
from running.domain.session import PlannedBlock, PlannedStep, SessionType
from running.domain.workout import StepKind


class FigureKind(StrEnum):
    PACE_VS_TARGET = "pace_vs_target"  # s/km, with the target range
    TIME_IN_ZONE = "time_in_zone"  # % of time in the HR range
    DISTANCE = "distance"  # m
    AVERAGE_PACE = "average_pace"  # s/km, GAP when the run has one
    AVERAGE_HR = "average_hr"  # bpm
    # « tendance » (story 4.18), descriptive: value this run, low the weeks before
    HR_AT_PACE = "hr_at_pace"  # bpm
    DECOUPLING = "decoupling"  # %
    # The Épreuve (story 5.3): the chrono « à ta montre », low = high = the one aimed
    CHRONO = "chrono"  # s


@dataclass(frozen=True)
class Figure:
    kind: FigureKind
    value: int
    low: int | None = None
    high: int | None = None


@dataclass(frozen=True)
class RunFacts:
    distance_m: int
    moving_time_s: int
    average_hr: int | None
    gap_s_per_km: int | None

    @property
    def average_pace(self) -> int | None:
        if self.gap_s_per_km is not None:
            return self.gap_s_per_km
        if self.distance_m <= 0:
            return None
        return round(self.moving_time_s * 1000 / self.distance_m)


PACE_TYPES = (
    SessionType.INTERVAL,
    SessionType.TEMPO,
    SessionType.THRESHOLD,
    SessionType.RACE_PACE,
    SessionType.TEST,
)


def figures(
    kind: SessionType | None,
    blocks: Sequence[PlannedBlock],
    laps: Sequence[RunLap],
    run: RunFacts,
    compliance: Compliance | None,
    trend: Figure | None = None,
    goal_time_s: int | None = None,
) -> list[Figure]:
    """Main first. `kind` None is a Course libre. Without its trend, a footing or a
    long run shows the average pace in its place."""
    steps = flatten(blocks)
    # The laps read now may differ from the ones judged (data edited afterwards):
    # then no Bloc figure, the run's own figures only.
    paired = (
        list(zip(steps, laps, strict=True))
        if compliance is not None
        and compliance.status is Status.EVALUATED
        and len(steps) == len(laps) == len(compliance.steps)
        else []
    )
    distance = Figure(FigureKind.DISTANCE, run.distance_m)
    pace = _average_pace(run)
    hr = Figure(FigureKind.AVERAGE_HR, run.average_hr) if run.average_hr else None
    if kind is SessionType.RACE:
        chrono = Figure(FigureKind.CHRONO, run.moving_time_s, goal_time_s, goal_time_s)
        return _present(chrono, distance, pace, hr)
    if kind in PACE_TYPES:
        fast = [(s, lap) for s, lap in paired if s.pace and s.kind is StepKind.ACTIVE]
        if fast:
            return _present(
                _pace_vs_target(fast), distance, _hr_of([lap for _, lap in fast])
            )
        return _present(pace, distance, hr)
    if kind in (SessionType.EASY, SessionType.RECOVERY):
        zone = _time_in_zone(paired, compliance)
        if zone:
            return _present(zone, distance, trend or pace)
        return _present(pace, distance, hr)
    if kind is SessionType.LONG:
        return _present(
            distance, _time_in_zone(paired, compliance) or hr, trend or pace
        )
    return _present(distance, pace, hr)


def _present(*items: Figure | None) -> list[Figure]:
    return [f for f in items if f is not None]


def _average_pace(run: RunFacts) -> Figure | None:
    pace = run.average_pace
    return Figure(FigureKind.AVERAGE_PACE, pace) if pace is not None else None


def _lap_pace(lap: RunLap) -> int | None:
    return lap.gap_s_per_km if lap.gap_s_per_km is not None else lap.pace_s_per_km


def _pace_vs_target(fast: list[tuple[PlannedStep, RunLap]]) -> Figure | None:
    """Distance-weighted average of the fast Blocs, against their range."""
    measured = [(lap.distance_m, _lap_pace(lap)) for _, lap in fast]
    measured = [(d, p) for d, p in measured if p is not None and d > 0]
    if not measured:
        return None
    total = sum(d for d, _ in measured)
    value = round(sum(d * p for d, p in measured) / total)
    low = min(s.pace.low for s, _ in fast if s.pace)
    high = max(s.pace.high for s, _ in fast if s.pace)
    return Figure(FigureKind.PACE_VS_TARGET, value, low, high)


def _hr_of(laps: list[RunLap]) -> Figure | None:
    timed = [(lap.moving_time_s, lap.average_hr) for lap in laps if lap.average_hr]
    total = sum(t for t, _ in timed)
    if not total:
        return None
    return Figure(FigureKind.AVERAGE_HR, round(sum(t * h for t, h in timed) / total))


def _time_in_zone(
    paired: list[tuple[PlannedStep, RunLap]], compliance: Compliance | None
) -> Figure | None:
    """Time-weighted share in range over the judged HR Blocs (the Conformité's)."""
    if compliance is None or not paired:
        return None
    judged = [
        (lap.moving_time_s, r.measured, r.low, r.high)
        for (step, lap), r in zip(paired, compliance.steps, strict=True)
        if step.hr is not None and r.measured is not None
    ]
    total = sum(t for t, *_ in judged)
    if not total:
        return None
    share = round(sum(t * m for t, m, *_ in judged) / total)
    return Figure(FigureKind.TIME_IN_ZONE, share, judged[0][2], judged[0][3])
