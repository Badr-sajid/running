"""The graph of a run (story 4.17, UX-DR37): what to draw, by type, from facts only.

A fractionné shows the pace of each repetition against its target; a long run its
HR then its pace; a footing its HR against the zone; anything else its pace. With
data missing, a message replaces a misleading curve."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from running.domain.compliance import (
    Basis,
    Compliance,
    Status,
    Verdict,
    flatten,
)
from running.domain.session import PlannedBlock, SessionType
from running.domain.workout import StepKind

STEP_S = 60  # one point a minute: enough for a phone, never a misleading spike
MIN_MOVE_M = 20  # below, the runner stood still: no pace for that minute
PACE_RANGE = (120, 900)  # s/km: a GPS jump outside it is left out, not drawn
MISSING = "Données de la montre incomplètes : pas de graphe pour cette Course."


class ChartKind(StrEnum):
    REPS = "reps"
    HR_PACE = "hr_pace"
    HR = "hr"
    PACE = "pace"
    NONE = "none"


@dataclass(frozen=True)
class RunSeries:
    time_s: tuple[int, ...]
    distance_m: tuple[float, ...]
    heartrate: tuple[int, ...]
    gap_m_per_s: tuple[float, ...]


@dataclass(frozen=True)
class Point:
    t_s: int
    pace_s_per_km: int | None
    hr: int | None


@dataclass(frozen=True)
class Rep:
    number: int  # 1, 2, … among the fast Blocs
    pace_s_per_km: int
    low: int
    high: int
    off_target: bool


@dataclass(frozen=True)
class Chart:
    kind: ChartKind
    reps: tuple[Rep, ...] = ()
    points: tuple[Point, ...] = ()
    hr_low: int | None = None  # the HR range of the footing, for its band
    hr_high: int | None = None
    message: str | None = None


PACE_TYPES = (
    SessionType.INTERVAL,
    SessionType.TEMPO,
    SessionType.THRESHOLD,
    SessionType.RACE_PACE,
    SessionType.TEST,
)


def chart(
    kind: SessionType | None,
    blocks: Sequence[PlannedBlock],
    compliance: Compliance | None,
    series: RunSeries | None,
) -> Chart:
    if kind in PACE_TYPES:
        reps = _reps(blocks, compliance)
        if reps:
            return Chart(ChartKind.REPS, reps=reps)
    pts = points(series) if series is not None else ()
    has_hr = any(p.hr for p in pts)
    has_pace = any(p.pace_s_per_km for p in pts)
    if kind is SessionType.LONG:
        if has_hr and has_pace:
            return Chart(ChartKind.HR_PACE, points=pts)
    elif kind in (SessionType.EASY, SessionType.RECOVERY):
        if has_hr:
            band = next((s.hr for s in flatten(blocks) if s.hr is not None), None)
            return Chart(
                ChartKind.HR,
                points=pts,
                hr_low=band.low if band else None,
                hr_high=band.high if band else None,
            )
    elif has_pace:
        return Chart(ChartKind.PACE, points=pts)
    return Chart(ChartKind.NONE, message=MISSING)


def _reps(blocks: Sequence[PlannedBlock], c: Compliance | None) -> tuple[Rep, ...]:
    if c is None or c.status is not Status.EVALUATED:
        return ()
    out = []
    for step, result in zip(flatten(blocks), c.steps, strict=True):
        if (
            step.kind is StepKind.ACTIVE
            and step.pace is not None
            and result.basis is not Basis.HR
            and result.measured is not None
        ):
            out.append(
                Rep(
                    len(out) + 1,
                    result.measured,
                    result.low,
                    result.high,
                    result.verdict is Verdict.OFF_TARGET,
                )
            )
    return tuple(out)


def points(series: RunSeries, step_s: int = STEP_S) -> tuple[Point, ...]:
    """One point per minute: mean HR, and the pace over that minute (GAP when
    intervals.icu computed it, else distance over time)."""
    n = len(series.time_s)
    if n < 2:
        return ()
    out: list[Point] = []
    start = 0
    while start < n - 1:
        t0 = series.time_s[start]
        end = start
        while end + 1 < n and series.time_s[end + 1] < t0 + step_s:
            end += 1
        end = min(end + 1, n - 1)
        out.append(
            Point(
                t0,
                _pace(series, start, end),
                _mean([h for h in series.heartrate[start:end] if h]),
            )
        )
        start = end
    return tuple(out)


def _pace(series: RunSeries, start: int, end: int) -> int | None:
    gap = [v for v in series.gap_m_per_s[start:end] if v]
    if gap:
        pace = round(1000 / (sum(gap) / len(gap)))
    else:
        if len(series.distance_m) <= end:
            return None
        moved = series.distance_m[end] - series.distance_m[start]
        elapsed = series.time_s[end] - series.time_s[start]
        if moved < MIN_MOVE_M or elapsed <= 0:
            return None
        pace = round(elapsed * 1000 / moved)
    return pace if PACE_RANGE[0] <= pace <= PACE_RANGE[1] else None


def _mean(values: list[int]) -> int | None:
    return round(sum(values) / len(values)) if values else None
