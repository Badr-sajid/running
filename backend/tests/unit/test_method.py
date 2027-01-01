"""Story 3.3: a Méthode suited to my volume (FR-5, AD-12)."""

from datetime import date, timedelta

from running.domain.guards import DoneRun, Guard, PlannedSession
from running.domain.method import (
    Method,
    bands,
    choose,
    intensity_budget,
    light_week_rhythm,
    recent_weekly_km,
)
from running.domain.parameters import Parameters
from running.domain.session import SessionType

P = Parameters()
TODAY = date(2027, 3, 3)  # a Wednesday
MON = date(2027, 3, 1)


def weeks_of(*km_per_week: float) -> list[DoneRun]:
    """One run per week, the last one in the week before TODAY's."""
    n = len(km_per_week)
    return [
        DoneRun(MON - timedelta(days=7 * (n - i)), round(km * 1000))
        for i, km in enumerate(km_per_week)
    ]


def test_daniels_by_default_with_an_honest_reason() -> None:
    choice = choose(weeks_of(*[40] * 8), TODAY, P)
    assert choice.method is Method.DANIELS
    assert "40 km" in choice.reason
    assert "peu d'écart entre méthodes" in choice.reason


def test_polarised_above_70_km() -> None:
    assert choose(weeks_of(*[80] * 8), TODAY, P).method is Method.POLARIZED
    assert choose(weeks_of(*[70] * 8), TODAY, P).method is Method.DANIELS


def test_the_mean_leaves_out_light_weeks() -> None:
    # 8 normal weeks at 50 km and one light week at 30 km between them
    done = weeks_of(50, 50, 50, 30, 50, 50, 50, 50, 50)
    assert recent_weekly_km(done, TODAY, P) == 50


def planned_week(start: date, metres: int, intensity: dict[str, int]):
    return PlannedSession(
        day=start,
        kind=SessionType.EASY,
        distance_m=metres,
        duration_s=sum(intensity.values()),
        intensity_s=intensity,
    )


def test_daniels_band_caps_t_i_and_r() -> None:
    ok = planned_week(MON, 40000, {"Z2": 9000, "T": 900, "I": 700, "R": 400})
    too_much_t = planned_week(MON, 40000, {"Z2": 8000, "T": 1500})

    assert bands([ok], Method.DANIELS, 265, P) == []
    (violation,) = bands([too_much_t], Method.DANIELS, 265, P)
    assert violation.guard is Guard.INTENSITY_BAND
    assert "T à 16 % du temps (25 min), 10 % max, soit 15 min au plus" in (
        violation.message
    )


def test_polarised_band() -> None:
    ok = planned_week(MON, 80000, {"Z2": 8000, "Z3": 500, "Z5": 1200})
    no_hard = planned_week(MON, 80000, {"Z2": 9500, "Z3": 500})

    assert bands([ok], Method.POLARIZED, 265, P) == []
    assert (
        "Z4-Z5 à 0 %, 10 % min" in bands([no_hard], Method.POLARIZED, 265, P)[0].message
    )


def test_taper_weeks_are_not_judged() -> None:
    week = planned_week(MON, 20000, {"Z2": 2000, "T": 1000})
    assert bands([week], Method.DANIELS, 265, P, taper_from=MON) == []


def sessions(*km_per_week: float) -> list[PlannedSession]:
    return [
        PlannedSession(MON + timedelta(days=7 * i), SessionType.EASY, km * 1000, 0)
        for i, km in enumerate(km_per_week)
    ]


def test_a_light_week_is_at_most_75_percent_and_comes_every_3_or_4_weeks() -> None:
    assert light_week_rhythm([], sessions(40, 42, 44, 30, 44, 46, 31), P) == []
    (late,) = light_week_rhythm([], sessions(40, 42, 44, 46, 34), P)
    assert late.guard is Guard.LIGHT_WEEK
    # 36 km is 82 % of 44: not light, so four normal weeks in a row
    assert light_week_rhythm([], sessions(40, 42, 44), P) == []
    assert light_week_rhythm([], sessions(40, 42, 44, 36), P) != []


def test_the_intensity_allowed_per_week_is_computed_before_generation() -> None:
    # 5 h a week in Daniels: T 30 min, I 24 min, R 15 min
    assert intensity_budget(18000, Method.DANIELS, P) == {"T": 30, "I": 24, "R": 15}


def test_daniels_keeps_most_of_the_time_easy() -> None:
    steady = planned_week(MON, 40000, {"Z2": 3000, "Z3": 6000})
    (violation,) = bands([steady], Method.DANIELS, 265, P)
    assert "endurance (Z1-Z2) à 33 % du temps, 50 % min" in violation.message
    half = planned_week(MON, 40000, {"Z2": 4500, "Z3": 4500})
    assert bands([half], Method.DANIELS, 265, P) == []
