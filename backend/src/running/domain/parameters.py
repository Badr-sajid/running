"""Adjustable values (AD-11). Defaults live here; a parameter_set version pins them.

Only the values the stories built so far use are here; later stories add theirs.
A change of a default only reaches the athlete through a new parameter_set version.
"""

from dataclasses import asdict, dataclass, fields
from typing import Any


@dataclass(frozen=True)
class Parameters:
    # import (AD-2, AD-6)
    import_batch_days: int = 30
    stream_depth_days: int = 400  # at least 12 months
    history_ready_months: int = 12
    # A sync reads again this many days before the last successful one: late uploads,
    # edits and deletions of recent activities are seen (AD-6).
    sync_overlap_days: int = 7
    # pace threshold (AD-27)
    threshold_distances_m: tuple[int, ...] = (1609, 3000, 5000, 10000)
    threshold_min_distances: int = 2
    threshold_window_days: int = 112  # 16 weeks
    threshold_bootstrap_window_days: int = 365  # 12 months
    threshold_min_s_per_km: int = 150  # 2:30 /km
    threshold_max_s_per_km: int = 600  # 10:00 /km
    # profile (FR-2, FR-3)
    hr_zone_count: int = 5
    trend_days: int = 28

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, values: dict[str, Any]) -> "Parameters":
        known = {f.name: f for f in fields(cls)}
        kept = {k: v for k, v in values.items() if k in known}
        for name, value in kept.items():
            if isinstance(getattr(cls(), name), tuple):
                kept[name] = tuple(value)
        return cls(**kept)
