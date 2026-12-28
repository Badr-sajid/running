"""Stories 4.4 to 4.6: the run screen, after the Ressenti only (FR13 to FR15)."""

from datetime import datetime

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_attachment_answer import active, first_workout

from running.application.attachment import attach_runs
from running.application.compliance import evaluate_compliances
from running.application.ports.facts import ReceivedRun, RunSummary
from running.domain.compliance import RunLap, flatten


def lap_for(step, *, slow: int = 0) -> RunLap:
    """A lap of the watch that follows the Bloc, on target unless `slow`."""
    pace = (step.pace.low + step.pace.high) // 2 + slow if step.pace else 330
    seconds = step.duration_s or round(step.distance_m * pace / 1000)
    metres = step.distance_m or seconds * 1000 / pace
    hr = ((step.hr.low + step.hr.high) // 2,) if step.hr else (140,)
    return RunLap(
        seconds,
        float(metres),
        hr[0],
        pace,
        hr * (seconds + 1),
        tuple(range(seconds + 1)),
    )


def ran(api, *, slow: int = 0, laps: list[RunLap] | None = None):
    w = first_workout(api)
    at = datetime(w.day.year, w.day.month, w.day.day, 18, 0)
    api.facts.received = [ReceivedRun("i70", at, w.distance_m, w.duration_s)]
    api.facts.summaries["i70"] = RunSummary(
        "i70", at, w.distance_m, w.duration_s, 150, 300, "strava"
    )
    api.facts.run_laps["i70"] = (
        laps if laps is not None else [lap_for(s, slow=slow) for s in flatten(w.blocks)]
    )
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)
    evaluate_compliances(api.store, api.facts, FixedClock(), ATHLETE_ID)
    return w


def test_the_run_waits_for_its_feeling() -> None:
    api = active()
    ran(api)
    answer = api.http.get("/runs/i70")
    assert answer.status_code == 409
    assert answer.json()["code"] == "FEELING_REQUIRED"
    assert api.http.get("/runs/nope").status_code == 404


def test_each_bloc_is_judged_and_the_state_of_the_day_follows() -> None:
    api = active()
    w = ran(api)
    api.facts.temperatures["i70"] = 21.36
    api.http.post("/feelings", json={"icu_activity_id": "i70", "value": "hard"})

    run = api.http.get("/runs/i70").json()

    assert run["workout_id"] == str(w.id)
    assert run["compliance_status"] == "evaluated"
    assert (run["score_pct"], run["respected"]) == (100, True)
    assert len(run["blocks"]) == len(flatten(w.blocks))
    assert {b["verdict"] for b in run["blocks"]} <= {"respected", "not_judged"}
    assert run["state"] == {
        "feeling": "hard",
        "respected": True,
        "label": "à la limite, à surveiller",
    }
    assert run["temperature_c"] == 21.4 and run["raw_pace"] is False
    assert run["figures"] and run["global_reason"] is None
    assert run["intervals_url"] == "https://intervals.icu/activities/i70"
    assert api.http.get(f"/workouts/{w.id}").json()["run_id"] == "i70"


def test_laps_that_do_not_follow_the_blocs_give_a_global_analysis() -> None:
    api = active()
    w = ran(api, laps=[RunLap(600, 2000.0, 150, 300)] * 7)
    api.http.post("/feelings", json={"icu_activity_id": "i70", "value": "normal"})

    run = api.http.get("/runs/i70").json()

    assert run["workout_id"] == str(w.id)
    assert run["compliance_status"] == "not_evaluable"
    assert run["blocks"] == []
    assert run["global_reason"].startswith("Les tours de la montre")
    assert run["temperature_c"] is None
    assert run["state"]["label"] == "normal · non comparé au plan"


def test_the_conformite_stays_once_the_feeling_is_given() -> None:
    api = active()
    ran(api)
    api.http.post("/feelings", json={"icu_activity_id": "i70", "value": "easy"})
    before = api.http.get("/runs/i70").json()

    api.facts.run_laps["i70"] = []  # the watch data changes afterwards
    evaluate_compliances(api.store, api.facts, FixedClock(), ATHLETE_ID)

    after = api.http.get("/runs/i70").json()
    for key in ("compliance_status", "score_pct", "respected", "state"):
        assert after[key] == before[key]
    assert [b["verdict"] for b in after["blocks"]] == [
        b["verdict"] for b in before["blocks"]
    ]


def test_a_seance_past_the_cap_carries_its_warning_until_it_fits() -> None:
    api = active()
    w = first_workout(api)
    short = datetime(2026, 12, 26, 9, 0)
    api.facts.received = [ReceivedRun("i5", short, w.distance_m // 2, 1500)]

    shown = api.http.get(f"/workouts/{w.id}").json()
    assert shown["cap_warning"].startswith(f"{w.distance_m // 1000} km : +")
    plan_id = shown["plan_id"]
    weeks = api.http.get(f"/plans/{plan_id}").json()["weeks"]
    flagged = [x for wk in weeks for x in wk["workouts"] if x["cap_warning"]]
    assert [x["id"] for x in flagged] == [str(w.id)]

    api.facts.received = [ReceivedRun("i5", short, w.distance_m, 2700)]
    assert api.http.get(f"/workouts/{w.id}").json()["cap_warning"] is None
