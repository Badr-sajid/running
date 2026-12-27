"""A trend line in words, never a graph (FR-3, UX-DR12)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Trend:
    latest: float | None
    latest_day: date | None
    before: float | None  # value `days` days before the latest, if measured near then

    @property
    def empty(self) -> bool:
        return self.latest is None


def trend(
    series: Sequence[tuple[date, float | None]], days: int, slack_days: int = 3
) -> Trend:
    """Latest measured value, and the one measured about `days` days before it.

    A day without a measure stays empty: nothing is interpolated.
    """
    measured = sorted((d, v) for d, v in series if v is not None)
    if not measured:
        return Trend(None, None, None)
    latest_day, latest = measured[-1]
    target = latest_day - timedelta(days=days)
    near = [
        (abs((d - target).days), v)
        for d, v in measured
        if abs((d - target).days) <= slack_days
    ]
    before = min(near)[1] if near else None
    return Trend(latest, latest_day, before)
