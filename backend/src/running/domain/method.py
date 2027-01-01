"""The Méthode, chosen by the code, and its bands (FR-5, AD-12, story 3.3).

Daniels (pyramidal) by default, polarised above a weekly volume. The studies show
little difference between methods, and the reason says so honestly.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from running.domain.guards import (
    DoneRun,
    Guard,
    PlannedSession,
    Violation,
    light_weeks,
    monday,
    weekly_volumes,
)
from running.domain.intensity import IntensityRef, pace_zone_of
from running.domain.parameters import Parameters


class Method(StrEnum):
    DANIELS = "daniels"
    POLARIZED = "polarized"


@dataclass(frozen=True)
class MethodChoice:
    method: Method
    reason: str
    weekly_km: float


def recent_weekly_km(done: Sequence[DoneRun], today: date, p: Parameters) -> float:
    """Mean volume of the last `method_weeks` complete weeks that were not light."""
    weeks = weekly_volumes(done, [])
    start = monday(today) - timedelta(days=7 * p.method_lookback_weeks)
    span = {
        start + timedelta(days=7 * i): weeks.get(start + timedelta(days=7 * i), 0)
        for i in range(p.method_lookback_weeks)
    }
    light = light_weeks(span, p)
    kept = [v for w, v in span.items() if w not in light][-p.method_weeks :]
    return sum(kept) / len(kept) / 1000 if kept else 0.0


def choose(done: Sequence[DoneRun], today: date, p: Parameters) -> MethodChoice:
    weekly = recent_weekly_km(done, today, p)
    shown = f"{weekly:.0f}"
    if weekly > p.polarized_above_km:
        return MethodChoice(
            Method.POLARIZED,
            f"Polarisée : tu cours en moyenne {shown} km par semaine, au-delà de "
            f"{p.polarized_above_km} km. Les études montrent peu d'écart entre "
            "méthodes ; celle-ci colle à ton volume.",
            weekly,
        )
    return MethodChoice(
        Method.DANIELS,
        f"Daniels : tu cours en moyenne {shown} km par semaine. Les études montrent "
        "peu d'écart entre méthodes ; celle-ci colle à ton volume.",
        weekly,
    )


# --- intensity bands ---------------------------------------------------------------


def _zone(ref: str, threshold: int, goal_pace: float | None, p: Parameters) -> int:
    """The zone a reference is counted in for the bands (AD-8)."""
    r = IntensityRef(ref)
    if r.zone is not None:
        return r.zone
    if r is IntensityRef.GOAL:
        assert goal_pace is not None
        return pace_zone_of(goal_pace, threshold, p)
    return {"E": 2, "M": 3, "T": 4, "I": 5, "R": 5}[r.value]


def week_shares(
    sessions: Sequence[PlannedSession],
    threshold: int,
    p: Parameters,
    goal_pace: float | None = None,
) -> dict[str, float]:
    """Share of the week's planned time per Daniels pace and per zone."""
    total = 0
    by: dict[str, int] = {}
    for s in sessions:
        for ref, seconds in (s.intensity_s or {}).items():
            total += seconds
            zone = _zone(ref, threshold, goal_pace, p)
            by[f"Z{zone}"] = by.get(f"Z{zone}", 0) + seconds
            daniels = {"T": "T", "I": "I", "R": "R"}.get(ref)
            if daniels is None and ref in ("Z4", "GOAL") and zone == 4:
                daniels = "T"
            if daniels is None and ref in ("Z5", "GOAL") and zone == 5:
                daniels = "I"
            if daniels:
                by[daniels] = by.get(daniels, 0) + seconds
    return {k: v / total for k, v in by.items()} if total else {}


def bands(
    planned: Sequence[PlannedSession],
    method: Method,
    threshold: int,
    p: Parameters,
    goal_pace: float | None = None,
    taper_from: date | None = None,
) -> list[Violation]:
    """Each week out of the taper keeps the Méthode's band (story 3.3)."""
    weeks: dict[date, list[PlannedSession]] = {}
    for s in planned:
        if taper_from is None or s.day < taper_from:
            weeks.setdefault(monday(s.day), []).append(s)
    out = []
    for week, sessions in sorted(weeks.items()):
        share = week_shares(sessions, threshold, p, goal_pace)
        if method is Method.DANIELS:
            limits = (
                ("T", p.daniels_t_max_pct),
                ("I", p.daniels_i_max_pct),
                ("R", p.daniels_r_max_pct),
            )
            total = sum(x.duration_s for x in sessions)
            easy = share.get("Z1", 0) + share.get("Z2", 0)
            if share and easy * 100 < p.daniels_easy_min_pct:
                out.append(
                    _band(
                        week,
                        f"endurance (Z1-Z2) à {pct(easy, p.daniels_easy_min_pct)} du "
                        f"temps, {p.daniels_easy_min_pct} % min",
                    )
                )
            for key, limit in limits:
                if share.get(key, 0) * 100 > limit:
                    # In minutes too, so the next attempt knows how much to cut.
                    now = round(share[key] * total / 60)
                    most = total * limit // 6000
                    out.append(
                        _band(
                            week,
                            f"{key} à {pct(share[key], limit)} du temps ({now} min), "
                            f"{limit} % max, soit {most} min au plus",
                        )
                    )
        else:
            easy = share.get("Z1", 0) + share.get("Z2", 0)
            hard = share.get("Z4", 0) + share.get("Z5", 0)
            if easy * 100 < p.polarized_easy_min_pct:
                out.append(
                    _band(
                        week,
                        f"Z1-Z2 à {pct(easy, p.polarized_easy_min_pct)}, "
                        f"{p.polarized_easy_min_pct} % min",
                    )
                )
            if share.get("Z3", 0) * 100 > p.polarized_z3_max_pct:
                out.append(
                    _band(
                        week,
                        f"Z3 à {pct(share['Z3'], p.polarized_z3_max_pct)}, "
                        f"{p.polarized_z3_max_pct} % max",
                    )
                )
            if hard * 100 < p.polarized_hard_min_pct:
                out.append(
                    _band(
                        week,
                        f"Z4-Z5 à {pct(hard, p.polarized_hard_min_pct)}, "
                        f"{p.polarized_hard_min_pct} % min",
                    )
                )
    return out


def pct(share: float, limit: int | None = None) -> str:
    """« 12 % »; « 10,3 % » when the rounded share would read as the limit itself."""
    value = share * 100
    if limit is not None and round(value) == limit:
        return f"{value:.1f}".replace(".", ",") + " %"
    return f"{round(value)} %"


def _band(week: date, detail: str) -> Violation:
    return Violation(
        Guard.INTENSITY_BAND,
        f"Semaine du {week:%d/%m} : {detail}.",
        week,
    )


def light_week_rhythm(
    done: Sequence[DoneRun], planned: Sequence[PlannedSession], p: Parameters
) -> list[Violation]:
    """A light week comes back every 3 or 4 weeks (story 3.3): between two light
    weeks, 2 or 3 normal ones. Only the weeks of the Plan are judged."""
    weeks = weekly_volumes(done, planned)
    light = light_weeks(weeks, p)
    plan_weeks = sorted({monday(s.day) for s in planned})
    shortest, longest = p.light_week_every
    out = []
    run = 0
    for week in plan_weeks:
        if week in light:
            if 0 < run < shortest - 1:
                out.append(
                    Violation(
                        Guard.LIGHT_WEEK,
                        f"Semaine du {week:%d/%m} allégée trop tôt : "
                        f"une semaine allégée toutes les {shortest} à {longest}.",
                        week,
                    )
                )
            run = 0
            continue
        run += 1
        if run == longest:
            out.append(
                Violation(
                    Guard.LIGHT_WEEK,
                    f"Semaine du {week:%d/%m} : il faut une semaine allégée toutes "
                    f"les {shortest} à {longest} semaines.",
                    week,
                )
            )
            run = 0
    return out


def intensity_budget(weekly_s: int, method: Method, p: Parameters) -> dict[str, int]:
    """Minutes of intensity allowed per week, given to the LLM before it generates."""
    if method is Method.DANIELS:
        caps = {
            "T": p.daniels_t_max_pct,
            "I": p.daniels_i_max_pct,
            "R": p.daniels_r_max_pct,
        }
        return {k: weekly_s * v // 6000 for k, v in caps.items()}
    return {
        "Z3_max": weekly_s * p.polarized_z3_max_pct // 6000,
        "Z4_Z5_min": weekly_s * p.polarized_hard_min_pct // 6000,
    }
