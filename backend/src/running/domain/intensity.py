"""Intensity references and their resolution into absolute ranges (AD-8, ADR 0005).

A Bloc's target is a reference: a zone among five (pace or heart rate), a Daniels pace
E, M, T, I or R, or GOAL, the race pace. The code resolves it into a range: s/km for a
pace, bpm for a heart rate. The LLM never gives a value, only a reference.
"""

from dataclasses import dataclass
from enum import StrEnum

from running.domain.hr_zones import HrZones as ImportedHrZones
from running.domain.parameters import Parameters


class IntensityRef(StrEnum):
    Z1 = "Z1"
    Z2 = "Z2"
    Z3 = "Z3"
    Z4 = "Z4"
    Z5 = "Z5"
    E = "E"
    M = "M"
    T = "T"
    I = "I"  # noqa: E741  Daniels' own letter
    R = "R"
    GOAL = "GOAL"

    @property
    def zone(self) -> int | None:
        """1 to 5 for a zone reference, None otherwise."""
        return int(self.value[1]) if self.value.startswith("Z") else None


DANIELS = (
    IntensityRef.E,
    IntensityRef.M,
    IntensityRef.T,
    IntensityRef.I,
    IntensityRef.R,
)


@dataclass(frozen=True)
class PaceBand:
    """Absolute pace range in s/km; `low` is the fast end."""

    low: int
    high: int

    @property
    def middle(self) -> float:
        return (self.low + self.high) / 2

    def display(self) -> int:
        """The single value to show: the middle, rounded to 5 s/km (AD-8)."""
        return int(5 * round(self.middle / 5))


@dataclass(frozen=True)
class HrBand:
    """Absolute heart-rate range in bpm, and the intervals.icu zones it covers.

    `low` is 0 for zone 1: intervals.icu zone 1 has no lower bound.
    """

    low: int
    high: int
    first_zone: int
    last_zone: int


class GenerationRefused(ValueError):
    """A Plan cannot be built from these settings; `code` names the cause."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _pace_from_pct(threshold_s_per_km: int, pct: tuple[float, float]) -> PaceBand:
    # A percentage of the speed: a higher one is a faster, so shorter, pace.
    slow, fast = (threshold_s_per_km * 100 / p for p in pct)
    return PaceBand(low=round(fast), high=round(slow))


def pace_zone(zone: int, threshold_s_per_km: int, parameters: Parameters) -> PaceBand:
    return _pace_from_pct(threshold_s_per_km, parameters.pace_zone_pct[zone - 1])


def daniels_pace(
    ref: IntensityRef, threshold_s_per_km: int, parameters: Parameters
) -> PaceBand:
    pct = {
        IntensityRef.E: parameters.daniels_e_pct,
        IntensityRef.M: parameters.daniels_m_pct,
        IntensityRef.T: parameters.daniels_t_pct,
        IntensityRef.I: parameters.daniels_i_pct,
        IntensityRef.R: parameters.daniels_r_pct,
    }[ref]
    return _pace_from_pct(threshold_s_per_km, pct)


def goal_pace(goal_time_s: int, distance_m: int, parameters: Parameters) -> PaceBand:
    """Race pace: time ÷ distance, widened by a parameter, the same for every distance
    (AR35, AD-10)."""
    pace = round(goal_time_s * 1000 / distance_m)
    width = parameters.goal_pace_width_s
    return PaceBand(low=pace - width, high=pace + width)


def resolve_pace(
    ref: IntensityRef,
    threshold_s_per_km: int,
    parameters: Parameters,
    goal: PaceBand | None = None,
) -> PaceBand:
    if ref is IntensityRef.GOAL:
        if goal is None:
            raise ValueError("GOAL needs the Plan's race pace")
        return goal
    if ref.zone is not None:
        return pace_zone(ref.zone, threshold_s_per_km, parameters)
    return daniels_pace(ref, threshold_s_per_km, parameters)


def check_hr_zones(zones: ImportedHrZones) -> None:
    """Five finite zones are needed to target heart rate (AD-8)."""
    if zones.too_few:
        raise GenerationRefused(
            "HR_ZONES_TOO_FEW",
            f"{zones.imported_count} zones de FC dans intervals.icu, il en faut 5.",
        )


def resolve_hr(first: int, last: int, zones: ImportedHrZones) -> HrBand:
    """Heart-rate zones `first` to `last` of the five, in bpm (AD-8)."""
    check_hr_zones(zones)
    low = 0 if first == 1 else zones.bounds[first - 2] + 1
    return HrBand(
        low=low, high=zones.bounds[last - 1], first_zone=first, last_zone=last
    )


def approx_pace(zone: int, threshold_s_per_km: int, parameters: Parameters) -> PaceBand:
    """The approximate pace of a Bloc targeted in heart-rate zone `zone`: the pace zone
    of the same number (AD-8). Shown with « ≈ », used for planned distances, never
    published and never judged."""
    return pace_zone(zone, threshold_s_per_km, parameters)


def pace_zone_of(pace_s_per_km: float, threshold_s_per_km: int, p: Parameters) -> int:
    """The pace zone a pace falls in, for the intensity bands (AD-8, story 3.3)."""
    for zone in range(5, 0, -1):
        if pace_s_per_km <= pace_zone(zone, threshold_s_per_km, p).high:
            return zone
    return 1
