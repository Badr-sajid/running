"""Story 4.12: « Dernier feedback », the week's progress and its Courses libres."""

from datetime import datetime

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_attachment_answer import active, first_workout

from running.application.attachment import attach_runs
from running.application.ports.facts import ReceivedRun


def received(api, *runs: ReceivedRun) -> None:
    api.facts.received = list(runs)
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)


def test_a_run_waiting_for_its_feeling_shows_no_figure_then_is_the_last_feedback() -> (
    None
):
    api = active()
    w = first_workout(api)
    at = datetime(w.day.year, w.day.month, w.day.day, 18, 0)
    received(api, ReceivedRun("i90", at, w.distance_m, 2700))

    runs = api.http.get("/runs").json()
    assert runs["last_feedback"] is None
    (item,) = runs["runs"]
    assert (item["feeling_pending"], item["distance_m"]) == (True, None)
    assert item["workout_name"] == w.snapshot["name"]

    api.http.post("/feelings", json={"icu_activity_id": "i90", "value": "easy"})
    last = api.http.get("/runs").json()["last_feedback"]
    assert (last["icu_activity_id"], last["distance_m"]) == ("i90", w.distance_m)


def test_the_week_progress_counts_the_seances_realisees() -> None:
    api = active()
    w = first_workout(api)
    card = api.http.get("/plan-state").json()["active"]
    total = card["week_total"]
    assert (card["week_done"], total) == (0, total) and total >= 1

    at = datetime(w.day.year, w.day.month, w.day.day, 18, 0)
    received(api, ReceivedRun("i91", at, w.distance_m, 2700))
    card = api.http.get("/plan-state").json()["active"]
    assert (card["week_done"], card["week_total"]) == (1, total)


def test_a_course_libre_is_listed_at_its_date_without_counting() -> None:
    api = active()
    w = first_workout(api)
    free_day = datetime(w.day.year, w.day.month, w.day.day + 1, 7, 0)
    received(api, ReceivedRun("i92", free_day, 5000, 1500))
    plan_id = api.http.get("/plan-state").json()["active"]["plan_id"]
    plan = api.http.get(f"/plans/{plan_id}").json()

    week = next(wk for wk in plan["weeks"] if wk["free_runs"])
    (free,) = week["free_runs"]
    assert free["icu_activity_id"] == "i92" and free["feeling_pending"] is True
    assert week["distance_m"] == sum(
        x["distance_m"] for x in week["workouts"] if x["status"] != "cancelled"
    )
