"""The overload detector (FR16, AD-29): two pure functions, the same for the app and
for tools/calibrate.

Only the resting HR and the sleep duration are read (NFR10): HRV, sleep stages and
sleep scores never reach this module.
"""

import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from running.domain.feeling import Feeling
from running.domain.parameters import Parameters

RESTING_HR = "resting_hr"
SLEEP = "sleep"

# A day as gold gives it: (day, resting HR in bpm, sleep in seconds).
type RestValues = tuple[date, int | None, int | None]


@dataclass(frozen=True)
class Signal:
    name: str  # RESTING_HR or SLEEP
    days: int  # measured days in the Ligne de base
    needed: int
    mean: float | None  # Ligne de base
    spread: float | None  # its own variability: standard deviation of the days
    recent: float | None  # mean of the last days, missing days left out
    gap: float | None  # recent against the mean, in spreads; > 0 is the worse side

    @property
    def ready(self) -> bool:
        """A signal without a sufficient Ligne de base is ignored (AD-29)."""
        return self.gap is not None

    def degraded(self, parameters: Parameters) -> bool:
        return self.gap is not None and self.gap >= parameters.overload_gap_spreads


def _signal(
    name: str,
    values: Sequence[tuple[date, float]],
    today: date,
    parameters: Parameters,
    worse: int,  # +1: higher is worse (HR); -1: lower is worse (sleep)
) -> Signal:
    recent_from = today - timedelta(days=parameters.overload_recent_days - 1)
    base_from = recent_from - timedelta(days=parameters.overload_baseline_window_days)
    base = [v for d, v in values if base_from <= d < recent_from]
    recent = [v for d, v in values if recent_from <= d <= today]
    needed = parameters.overload_baseline_min_days
    mean = statistics.fmean(base) if base else None
    spread = statistics.pstdev(base) if len(base) >= 2 else None
    recent_mean = (
        statistics.fmean(recent)
        if len(recent) >= parameters.overload_recent_min_days
        else None
    )
    gap = None
    if len(base) >= needed and mean is not None and spread and recent_mean is not None:
        gap = worse * (recent_mean - mean) / spread
    return Signal(name, len(base), needed, mean, spread, recent_mean, gap)


def objective_signals(
    days: Sequence[RestValues], today: date, parameters: Parameters
) -> tuple[Signal, Signal]:
    """Resting HR and sleep against their Ligne de base (FR16).

    A day without a measure is left out, never counted as zero.
    """
    hr = [(d, float(v)) for d, v, _ in days if v is not None and v > 0]
    sleep = [(d, float(v)) for d, _, v in days if v is not None and v > 0]
    return (
        _signal(RESTING_HR, hr, today, parameters, +1),
        _signal(SLEEP, sleep, today, parameters, -1),
    )


@dataclass(frozen=True)
class Decision:
    hard_runs: tuple[str, ...]  # the 🥵 in a row, oldest first
    degraded: tuple[Signal, ...]

    @property
    def firm(self) -> bool:
        """Both objective signals agree: the stronger lightening (addendum §2.2)."""
        return len(self.degraded) >= 2


def overload_decision(
    feelings: Sequence[tuple[str, Feeling]],
    signals: Sequence[Signal],
    parameters: Parameters,
) -> Decision | None:
    """3 🥵 in a row, unplanned runs included, and at least one degraded signal.

    `feelings` are the Ressentis in the order of their runs, oldest first.
    """
    streak = parameters.overload_hard_streak
    last = list(feelings)[-streak:]
    if len(last) < streak or any(value is not Feeling.HARD for _, value in last):
        return None
    degraded = tuple(s for s in signals if s.degraded(parameters))
    if not degraded:
        return None
    return Decision(tuple(run for run, _ in last), degraded)


@dataclass(frozen=True)
class Measured:
    """A degraded signal as the episode saw it: the measured gap, shown as is."""

    name: str
    gap: float  # in spreads
    recent: float
    mean: float


@dataclass(frozen=True)
class Episode:
    """`overload_episode` (AD-29): at most one open per athlete."""

    id: UUID
    triggered_on: date
    ended_on: date | None
    hard_runs: tuple[str, ...]
    measured: tuple[Measured, ...]
    proposal_id: UUID | None = None

    @property
    def open(self) -> bool:
        return self.ended_on is None


def measured(decision: Decision) -> tuple[Measured, ...]:
    return tuple(
        Measured(s.name, round(s.gap, 2), s.recent, s.mean)  # type: ignore[arg-type]
        for s in decision.degraded
    )


def new_fact(last: Episode, decision: Decision) -> bool:
    """A new episode needs a new 🥵 or a signal that worsens (AD-29)."""
    if decision.hard_runs[-1] not in last.hard_runs:
        return True
    before = {m.name: m.gap for m in last.measured}
    return any(
        s.name not in before or round(s.gap, 2) > before[s.name]  # type: ignore[arg-type]
        for s in decision.degraded
    )


# --- Calibration (story 8.3): the same objective_signals, replayed on the history.

CALIBRATION_KINDS = ("sick", "fatigue")


@dataclass(frozen=True)
class Dated:
    """A period of illness or fatigue dated by Badr (`calibration_episode`)."""

    id: UUID
    starts_on: date
    ends_on: date
    kind: str  # one of CALIBRATION_KINDS


@dataclass(frozen=True)
class Alert:
    """Consecutive days with at least one degraded signal."""

    first: date
    last: date


@dataclass(frozen=True)
class Report:
    gap_spreads: float
    evaluated_days: int  # days with at least one signal ready
    sleep_days: int  # days with a sleep duration received (AR10)
    detected: tuple[Dated, ...]
    missed: tuple[Dated, ...]
    false_alerts: tuple[Alert, ...]

    @property
    def met(self) -> bool:
        """FR16: most episodes detected, without a false alert."""
        dated = len(self.detected) + len(self.missed)
        return dated > 0 and 2 * len(self.detected) > dated and not self.false_alerts


def replay(
    days: Sequence[RestValues],
    dated: Sequence[Dated],
    parameters: Parameters,
) -> Report:
    """Every day of the history, as the app would have seen it that day."""
    measured = sorted(d for d, _, _ in days)
    alerts: list[Alert] = []
    evaluated = 0
    if measured:
        day, end = measured[0], measured[-1]
        while day <= end:
            signals = objective_signals(days, day, parameters)
            if any(s.ready for s in signals):
                evaluated += 1
            if any(s.degraded(parameters) for s in signals):
                if alerts and alerts[-1].last == day - timedelta(days=1):
                    alerts[-1] = Alert(alerts[-1].first, day)
                else:
                    alerts.append(Alert(day, day))
            day += timedelta(days=1)
    lead = timedelta(days=parameters.overload_calibration_lead_days)

    def covers(episode: Dated, alert: Alert) -> bool:
        return alert.first <= episode.ends_on + lead and alert.last >= (
            episode.starts_on - lead
        )

    detected = tuple(e for e in dated if any(covers(e, a) for a in alerts))
    missed = tuple(e for e in dated if e not in detected)
    false_alerts = tuple(a for a in alerts if not any(covers(e, a) for e in dated))
    return Report(
        parameters.overload_gap_spreads,
        evaluated,
        sum(1 for _, _, s in days if s is not None and s > 0),
        detected,
        missed,
        false_alerts,
    )
