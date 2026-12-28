"""Story 4.18: trends of fond, descriptive, from synthetic runs (AD-26, NFR8)."""

from datetime import date, datetime, timedelta

from unit.test_api_attachment_answer import active, first_workout
from unit.test_api_run_detail import ran
from unit.test_run_chart import steady

from running.application.ports.facts import RunSummary
from running.domain.fitness_trends import (
    PastRun,
    decoupling_pct,
    hr_at_comparable_pace,
)
from running.domain.parameters import Parameters
from running.domain.run_chart import RunSeries

P = Parameters()
DAY = date(2027, 1, 20)


def past(days_ago: int, pace: int, hr: int) -> PastRun:
    return PastRun(DAY - timedelta(days=days_ago), pace, hr)


def test_hr_at_comparable_pace_against_the_weeks_before() -> None:
    history = [past(30, 335, 150), past(20, 328, 148), past(10, 332, 146)]
    found = hr_at_comparable_pace(DAY, 330, 141, history, P)
    assert (found.hr, found.before, found.runs) == (141, 148, 3)


def test_too_few_comparable_runs_give_no_trend() -> None:
    history = [past(30, 335, 150), past(20, 300, 160), past(70, 330, 150)]
    assert hr_at_comparable_pace(DAY, 330, 141, history, P) is None


def test_decoupling_compares_speed_per_beat_between_halves() -> None:
    t = tuple(range(3601))
    series = RunSeries(
        t,
        tuple(i * 3.0 for i in t),
        tuple(140 if i < 1800 else 147 for i in t),
        (3.0,) * len(t),
    )
    assert decoupling_pct(series, P) == 5  # 147 / 140 − 1


def test_a_short_run_has_no_decoupling() -> None:
    assert decoupling_pct(steady(1200, 3.0, 140), P) is None


def test_the_footing_shows_its_trend_with_waiting_runs_left_out() -> None:
    api = active()
    w = first_workout(api)
    ran(api)
    run = api.facts.summaries["i70"]
    api.facts.summaries["i70"] = RunSummary(
        "i70", run.started_at, run.distance_m, run.moving_time_s, 141, 330, "strava"
    )
    for i, hr in enumerate((150, 148, 146)):
        at = datetime.combine(w.day - timedelta(days=10 + 7 * i), datetime.min.time())
        api.facts.summaries[f"h{i}"] = RunSummary(
            f"h{i}", at, 8000, 2640, hr, 332, "strava"
        )
    api.http.post("/feelings", json={"icu_activity_id": "i70", "value": "easy"})

    kinds = [f["kind"] for f in api.http.get("/runs/i70").json()["figures"]]
    assert kinds[-1] == "hr_at_pace"
    trend = api.http.get("/runs/i70").json()["figures"][-1]
    assert (trend["value"], trend["low"]) == (141, 148)
