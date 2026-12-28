"""Trends of fond (FR14, story 4.18): HR at comparable pace, pace / HR decoupling.

Descriptive results (AD-26): shown in « Tes données » with the word « tendance »,
never an input of a verdict, the Matrice, a guard or a Plan choice. A CI test keeps
the decision modules from importing this one."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from running.domain.parameters import Parameters
from running.domain.run_chart import RunSeries

USAGE = "descriptive"


@dataclass(frozen=True)
class PastRun:
    day: date
    pace_s_per_km: int
    average_hr: int


@dataclass(frozen=True)
class HrAtPace:
    hr: int  # this run
    before: int  # the comparable runs of the weeks before
    runs: int


def hr_at_comparable_pace(
    day: date,
    pace_s_per_km: int | None,
    average_hr: int | None,
    history: Sequence[PastRun],
    p: Parameters,
) -> HrAtPace | None:
    """This run's mean HR against the runs of the weeks before at about its pace.
    Too few comparable runs: no trend (the average pace takes its place)."""
    if pace_s_per_km is None or not average_hr:
        return None
    start = day - timedelta(days=p.trend_window_days)
    comparable = [
        r.average_hr
        for r in history
        if start <= r.day < day
        and abs(r.pace_s_per_km - pace_s_per_km) <= p.trend_pace_band_s
    ]
    if len(comparable) < p.trend_min_runs:
        return None
    return HrAtPace(
        average_hr, round(sum(comparable) / len(comparable)), len(comparable)
    )


def decoupling_pct(series: RunSeries | None, p: Parameters) -> int | None:
    """Pace / HR decoupling: how much the speed per heartbeat falls from the first
    half to the second (Pa:HR). Needs a long enough run with HR and distance."""
    if series is None or len(series.time_s) < 2:
        return None
    total = series.time_s[-1] - series.time_s[0]
    if total < p.trend_decoupling_min_s or len(series.distance_m) != len(series.time_s):
        return None
    mid = next(
        i for i, t in enumerate(series.time_s) if t - series.time_s[0] >= total / 2
    )
    halves = ((0, mid), (mid, len(series.time_s) - 1))
    ratios = []
    for a, b in halves:
        hr = [h for h in series.heartrate[a:b] if h]
        seconds = series.time_s[b] - series.time_s[a]
        metres = series.distance_m[b] - series.distance_m[a]
        if not hr or seconds <= 0 or metres <= 0:
            return None
        ratios.append((metres / seconds) / (sum(hr) / len(hr)))
    return round((ratios[0] / ratios[1] - 1) * 100)
