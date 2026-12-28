"""Conformité (FR13, AD-22): each Bloc against its lap, on facts only (AD-3).

A pace Bloc is judged on its GAP average (raw pace when the run has none, which is
said); a heart-rate Bloc on its time inside the stored range."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from running.domain.laps import (
    DISTANCE_SLACK_M,
    DISTANCE_SLACK_RATIO,
    TIME_SLACK_RATIO,
    TIME_SLACK_S,
)
from running.domain.parameters import Parameters
from running.domain.session import PlannedBlock, PlannedRepeat, PlannedStep


class Verdict(StrEnum):
    RESPECTED = "respected"
    OFF_TARGET = "off_target"
    NOT_JUDGED = "not_judged"


class Status(StrEnum):
    EVALUATED = "evaluated"
    NOT_EVALUABLE = "not_evaluable"


class Code(StrEnum):
    LAP_MISMATCH = "LAP_MISMATCH"
    UNPLANNED = "UNPLANNED"
    NO_JUDGED_STEP = "NO_JUDGED_STEP"


class Basis(StrEnum):
    GAP = "gap"
    RAW = "raw"  # no GAP for this run: judged on the raw pace (said)
    HR = "hr"


@dataclass(frozen=True)
class RunLap:
    moving_time_s: int
    distance_m: float
    average_hr: int | None
    gap_s_per_km: int | None
    heartrate: tuple[int, ...] = ()
    time_s: tuple[int, ...] = ()

    @property
    def pace_s_per_km(self) -> int | None:
        if self.distance_m <= 0:
            return None
        return round(self.moving_time_s * 1000 / self.distance_m)


@dataclass(frozen=True)
class StepResult:
    index: int  # the Bloc's place in the run, repeats written out
    verdict: Verdict
    basis: Basis
    measured: int | None  # s/km for a pace Bloc, % of time in range for an HR Bloc
    low: int  # the stored range: s/km (fast end first) or bpm
    high: int


@dataclass(frozen=True)
class Compliance:
    status: Status
    code: Code | None
    steps: tuple[StepResult, ...]
    score_pct: int | None  # respected over judged
    respected: bool | None
    raw_pace: bool  # judged without GAP


def flatten(blocks: Sequence[PlannedBlock]) -> list[PlannedStep]:
    steps: list[PlannedStep] = []
    for block in blocks:
        if isinstance(block, PlannedRepeat):
            steps.extend(list(block.steps) * block.count)
        else:
            steps.append(block)
    return steps


def fits(step: PlannedStep, lap: RunLap) -> bool:
    if step.duration_s is not None:
        slack = max(TIME_SLACK_S, step.duration_s * TIME_SLACK_RATIO)
        return abs(lap.moving_time_s - step.duration_s) <= slack
    assert step.distance_m is not None
    slack = max(DISTANCE_SLACK_M, step.distance_m * DISTANCE_SLACK_RATIO)
    return abs(lap.distance_m - step.distance_m) <= slack


def unplanned() -> Compliance:
    return Compliance(Status.NOT_EVALUABLE, Code.UNPLANNED, (), None, None, False)


def evaluate(
    blocks: Sequence[PlannedBlock], laps: Sequence[RunLap], p: Parameters
) -> Compliance:
    steps = flatten(blocks)
    raw = any(lap.gap_s_per_km is None for lap in laps)
    if len(steps) != len(laps) or not all(
        fits(s, lap) for s, lap in zip(steps, laps, strict=True)
    ):
        return Compliance(Status.NOT_EVALUABLE, Code.LAP_MISMATCH, (), None, None, raw)
    results = tuple(
        _judge(i, step, lap, p) for i, (step, lap) in enumerate(zip(steps, laps))
    )
    judged = [r for r in results if r.verdict is not Verdict.NOT_JUDGED]
    if not judged:
        return Compliance(
            Status.NOT_EVALUABLE, Code.NO_JUDGED_STEP, results, None, None, raw
        )
    good = sum(r.verdict is Verdict.RESPECTED for r in judged)
    score = round(good * 100 / len(judged))
    return Compliance(
        Status.EVALUATED,
        None,
        results,
        score,
        score >= p.compliance_respected_pct,
        raw,
    )


def _judge(index: int, step: PlannedStep, lap: RunLap, p: Parameters) -> StepResult:
    if step.pace is not None:
        basis = Basis.GAP if lap.gap_s_per_km is not None else Basis.RAW
        pace = lap.gap_s_per_km if lap.gap_s_per_km is not None else lap.pace_s_per_km
        tolerance = p.compliance_pace_tolerance_s
        # Too fast counts too (FR13): the range holds on both sides.
        ok = pace is not None and (
            step.pace.low - tolerance <= pace <= step.pace.high + tolerance
        )
        verdict = Verdict.RESPECTED if ok else Verdict.OFF_TARGET
        return StepResult(index, verdict, basis, pace, step.pace.low, step.pace.high)
    assert step.hr is not None
    band = step.hr
    if lap.moving_time_s < p.compliance_hr_min_step_s:
        return StepResult(
            index, Verdict.NOT_JUDGED, Basis.HR, None, band.low, band.high
        )
    share = in_range_pct(lap, band.low, band.high, p)
    if share is None:
        return StepResult(
            index, Verdict.NOT_JUDGED, Basis.HR, None, band.low, band.high
        )
    ok = share >= p.compliance_hr_in_zone_pct
    verdict = Verdict.RESPECTED if ok else Verdict.OFF_TARGET
    return StepResult(index, verdict, Basis.HR, share, band.low, band.high)


def in_range_pct(lap: RunLap, low: int, high: int, p: Parameters) -> int | None:
    """Share of the lap's time with the HR inside [low, high]. Past an hour only the
    first two thirds count: the drift at the end of a long run is normal (FR13)."""
    samples = list(zip(lap.time_s, lap.heartrate, strict=False))
    if len(samples) < 2:
        return None
    start = samples[0][0]
    span = samples[-1][0] - start
    if span > p.compliance_hr_long_step_s:
        end = start + span * 2 / 3
        samples = [(t, hr) for t, hr in samples if t <= end]
    inside = total = 0
    for (t, hr), (t_next, _) in zip(samples, samples[1:], strict=False):
        dt = t_next - t
        total += dt
        if hr and low <= hr <= high:
            inside += dt
    return round(inside * 100 / total) if total else None


def drift_on_last_third(lap: RunLap, high: int) -> bool:
    """The HR rises above the range in the last third only: shown as normal."""
    samples = list(zip(lap.time_s, lap.heartrate, strict=False))
    if len(samples) < 3:
        return False
    cut = len(samples) * 2 // 3
    head = [hr for _, hr in samples[:cut] if hr]
    tail = [hr for _, hr in samples[cut:] if hr]
    if not head or not tail:
        return False
    return max(head) <= high < sum(tail) / len(tail)


@dataclass(frozen=True)
class StoredCompliance:
    """A Conformité as kept for its run (AD-22)."""

    icu_activity_id: str
    workout_id: UUID | None  # the Séance it was judged against
    result: Compliance


def to_json(steps: tuple[StepResult, ...]) -> list[dict]:
    return [
        {
            "index": r.index,
            "verdict": r.verdict.value,
            "basis": r.basis.value,
            "measured": r.measured,
            "low": r.low,
            "high": r.high,
        }
        for r in steps
    ]


def from_json(rows: list[dict]) -> tuple[StepResult, ...]:
    return tuple(
        StepResult(
            r["index"],
            Verdict(r["verdict"]),
            Basis(r["basis"]),
            r["measured"],
            r["low"],
            r["high"],
        )
        for r in rows
    )
