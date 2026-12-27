"""Run HR zones of intervals.icu, brought to five (AD-8, FR-2)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class HrZones:
    bounds: tuple[int, ...]  # upper bound of each zone, bpm
    imported_count: int

    @property
    def too_few(self) -> bool:
        return self.imported_count < 5


def to_five(bounds: tuple[int, ...], count: int = 5) -> HrZones:
    """More zones than `count`: the highest ones merge into the last. Fewer: kept as is,
    flagged, never invented."""
    if len(bounds) <= count:
        return HrZones(tuple(bounds), len(bounds))
    return HrZones(tuple(bounds[: count - 1]) + (bounds[-1],), len(bounds))
