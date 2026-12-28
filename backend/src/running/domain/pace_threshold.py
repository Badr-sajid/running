"""Pace threshold estimated from best efforts by critical speed (AD-27, FR-2, FR-23)."""

import statistics
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum

from running.domain.parameters import Parameters


class Origin(StrEnum):
    INITIAL = "initial"
    MANUAL = "manual"
    BEST_EFFORT = "best_effort"
    PERIODIC = "periodic"
    RECOVERY = "recovery"


class ThresholdStatus(StrEnum):
    ESTIMATED = "estimated"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


@dataclass(frozen=True)
class Effort:
    day: date
    distance_m: int
    time_s: int
    basis: str  # "real" or "gap"


@dataclass(frozen=True)
class Estimate:
    s_per_km: int
    reason: str
    window_start: date
    basis: str


@dataclass(frozen=True)
class NoEstimate:
    reason: str


@dataclass(frozen=True)
class ThresholdVersion:
    id: object
    s_per_km: int
    origin: Origin
    status: ThresholdStatus
    reason: str
    estimated_on: date
    effective_from: date | None
    confirmed_at: datetime | None


class ImplausibleThreshold(ValueError):
    code = "THRESHOLD_OUT_OF_RANGE"


def critical_speed(points: Iterable[tuple[int, int]]) -> float:
    """Slope of distance on time, in m/s, for (time_s, distance_m) points.

    No correction of non-maximal efforts (AD-27).
    """
    times, distances = zip(*points, strict=True)
    slope, _ = statistics.linear_regression(times, distances)
    return slope


def _distance_name(metres: int) -> str:
    names = {1609: "1 mile", 21097: "semi", 42195: "marathon"}
    if metres in names:
        return names[metres]
    return f"{metres // 1000} km" if metres % 1000 == 0 else f"{metres} m"


def _weeks_or_months(days: int) -> str:
    return f"{days // 7} dernières semaines" if days < 300 else "12 derniers mois"


def estimate(
    efforts: Iterable[Effort], today: date, parameters: Parameters, window_days: int
) -> Estimate | NoEstimate:
    """The threshold from the best effort per distance of the window.

    The whole series is GAP if any effort has a GAP; else raw pace, said in the reason:
    a series never mixes both (AD-3).
    """
    start = today - timedelta(days=window_days)
    kept = [e for e in efforts if start <= e.day <= today]
    basis = "gap" if any(e.basis == "gap" for e in kept) else "real"
    best: dict[int, int] = {}
    for effort in kept:
        if (
            effort.basis == basis
            and effort.distance_m in parameters.threshold_distances_m
        ):
            best[effort.distance_m] = min(
                best.get(effort.distance_m, effort.time_s), effort.time_s
            )
    span = _weeks_or_months(window_days)
    if len(best) < parameters.threshold_min_distances:
        return NoEstimate(
            f"{len(best)} distance(s) exploitable(s) sur les {span} :"
            f" il en faut {parameters.threshold_min_distances}."
        )
    speed = critical_speed((time, distance) for distance, time in sorted(best.items()))
    if speed <= 0:
        return NoEstimate(
            f"Les meilleurs efforts des {span} ne donnent pas de vitesse."
        )
    names = ", ".join(_distance_name(d) for d in sorted(best))
    pace = " en allure brute (pas de GAP)" if basis == "real" else ""
    reason = f"Vitesse critique sur {len(best)} distances des {span} ({names}){pace}."
    return Estimate(round(1000 / speed), reason, start, basis)


def bootstrap(
    efforts: list[Effort], today: date, parameters: Parameters
) -> Estimate | NoEstimate:
    """First estimate: 16 weeks, else 12 months, else none (manual entry required)."""
    first = estimate(efforts, today, parameters, parameters.threshold_window_days)
    if isinstance(first, Estimate):
        return first
    return estimate(
        efforts, today, parameters, parameters.threshold_bootstrap_window_days
    )


def check_plausible(s_per_km: int, parameters: Parameters) -> int:
    if (
        not parameters.threshold_min_s_per_km
        <= s_per_km
        <= parameters.threshold_max_s_per_km
    ):
        raise ImplausibleThreshold(s_per_km)
    return s_per_km


def in_force(
    versions: Iterable[ThresholdVersion], day: date
) -> ThresholdVersion | None:
    """The confirmed version with the latest effective_from ≤ day (AD-27)."""
    candidates = [
        v
        for v in versions
        if v.status is ThresholdStatus.CONFIRMED
        and v.effective_from is not None
        and v.effective_from <= day
    ]
    # Same day, same instant: the later version wins (uuid7 ids are time-ordered).
    return max(
        candidates,
        key=lambda v: (v.effective_from, v.confirmed_at, str(v.id)),
        default=None,
    )
