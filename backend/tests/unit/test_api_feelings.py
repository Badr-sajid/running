"""Story 4.2: the Ressenti first, the figures after, on every route (AR27, AD-23)."""

from datetime import date, datetime

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_epic3 import Api

from running.application.attachment import attach_runs
from running.application.ports.facts import BestEffort, LoadDay, ReceivedRun

RUN_DAY = date(2026, 12, 29)
STARTED = datetime(2026, 12, 29, 18, 30)


def waiting(*, short_of_plan: bool = False) -> Api:
    """A Course libre run after the validation, waiting for its Ressenti."""
    api = Api()
    run = ReceivedRun("i50", STARTED, 10000, 2700)
    api.facts.received = [run]
    api.facts.latest = run
    api.facts.cover_since = date(2026, 1, 1)
    api.facts.efforts = [
        BestEffort("i40", date(2026, 12, 1), 10000, 2700, "gap"),
        BestEffort("i50", RUN_DAY, 10000, 2600, "gap"),  # a record, still hidden
    ]
    api.facts.load = [
        LoadDay(date(2026, 12, 27), 40, 50.0, -5.0),
        LoadDay(date(2026, 12, 28), 0, 49.0, -2.0),
        LoadDay(RUN_DAY, 60, 51.0, -8.0),  # this run's load, still hidden
    ]
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)
    return api


def test_a_waiting_run_shows_no_figure_anywhere() -> None:
    api = waiting()

    pending = api.http.get("/pending-actions").json()
    assert pending == {
        "feelings": [
            {
                "icu_activity_id": "i50",
                "started_at": STARTED.isoformat(),
                "workout_name": None,
            }
        ],
        "attachments": [],
        "proposals": [],
    }

    last = api.http.get("/sync-status").json()["last_run"]
    assert last == {
        "started_at": STARTED.isoformat(),
        "distance_m": None,
        "moving_time_s": None,
        "figures_hidden": True,
    }

    profile = api.http.get("/runner-profile").json()
    assert [e["time_s"] for e in profile["records"]["efforts"]] == [2700]
    assert profile["ctl"]["latest_day"] == "2026-12-28"


def test_a_feeling_once_given_opens_the_figures_and_never_changes() -> None:
    api = waiting()

    first = api.http.post("/feelings", json={"icu_activity_id": "i50", "value": "hard"})
    assert first.status_code == 201
    again = api.http.post("/feelings", json={"icu_activity_id": "i50", "value": "hard"})
    assert again.status_code == 201 and again.json() == first.json()
    other = api.http.post("/feelings", json={"icu_activity_id": "i50", "value": "easy"})
    assert other.status_code == 409
    assert other.json()["code"] == "FEELING_ALREADY_GIVEN"

    assert api.http.get("/pending-actions").json()["feelings"] == []
    last = api.http.get("/sync-status").json()["last_run"]
    assert (last["distance_m"], last["figures_hidden"]) == (10000, False)
    profile = api.http.get("/runner-profile").json()
    assert [e["time_s"] for e in profile["records"]["efforts"]] == [2600]
    assert profile["ctl"]["latest_day"] == RUN_DAY.isoformat()


def test_a_feeling_for_an_unknown_run_is_not_found() -> None:
    answer = waiting().http.post(
        "/feelings", json={"icu_activity_id": "nope", "value": "normal"}
    )
    assert answer.status_code == 404 and answer.json()["code"] == "RUN_NOT_FOUND"


def test_an_imported_run_asks_nothing_and_shows_its_figures() -> None:
    api = Api()
    old = ReceivedRun("i1", datetime(2026, 12, 20, 9, 0), 12000, 3600)
    api.facts.received = [old]
    api.facts.latest = old
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)

    assert api.http.get("/pending-actions").json()["feelings"] == []
    last = api.http.get("/sync-status").json()["last_run"]
    assert (last["distance_m"], last["figures_hidden"]) == (12000, False)
