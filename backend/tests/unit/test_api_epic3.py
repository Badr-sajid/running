"""The epic 3 routes, on in-memory ports: the generation job runs by hand."""

import json
from datetime import date, timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from support.fake_athletes import ATHLETE_ID, FakeAthletes, FixedClock, fake_services
from support.fakes import FakeFacts, FakeJobs, FakeStore
from support.llm import FakeLlm, good_plan, history, too_long_run

from running.api.app import create_app
from running.application.plans import run_generation
from running.application.ports.facts import BestEffort, RunDay
from running.application.publication import mark_disabled
from running.application.runner_profile import validate_profile
from running.domain.runner_profile import RunnerProfile

TODAY = date(2026, 12, 27)
MONDAY = TODAY + timedelta(days=1)
TARGET = MONDAY + timedelta(days=34)
GOAL = {
    "distance_m": 10000,
    "time_s": 2700,
    "target_day": TARGET.isoformat(),
    "max_sessions_per_week": 4,
    "secondary": ["ne pas me blesser"],
}
PROFILE = RunnerProfile(
    injuries_current="",
    injuries_past="",
    available_days=frozenset({"tue", "thu", "sat", "sun"}),
    long_run_day="sun",
    unavailabilities=(),
    timezone="Europe/Paris",
)


class Api:
    def __init__(self, validated: bool = True) -> None:
        self.store, self.jobs, self.facts = FakeStore(), FakeJobs(), FakeFacts()
        self.facts.run_days = [RunDay(r.day, r.distance_m) for r in history(MONDAY)]
        self.facts.efforts = [
            BestEffort("i1", TODAY - timedelta(30), 10000, 2640, "real")
        ]
        if validated:
            validate_profile(self.store, FixedClock(), ATHLETE_ID, PROFILE, 265)
        services = fake_services(
            FakeAthletes(), store=self.store, jobs=self.jobs, facts=self.facts
        )
        self.http = TestClient(create_app(services))

    def generated(self, *replies) -> str:
        goal = self.http.post("/goals", json=GOAL).json()["goal"]["id"]
        started = self.http.post(f"/goals/{goal}/plans")
        assert started.status_code == 202, started.json()
        plan_id = started.json()["plan_id"]
        self.work(plan_id, *replies)
        return plan_id

    def work(self, plan_id, *replies):
        run_generation(
            self.store,
            self.facts,
            FakeLlm(*(replies or (good_plan(MONDAY, TARGET),))),
            FixedClock(),
            ATHLETE_ID,
            UUID(plan_id),
            None,
        )


def test_the_goal_form_starts_from_the_profile() -> None:
    form = Api().http.get("/goal-form").json()
    assert form == {
        "profile_validated": True,
        "first_possible_day": (TODAY + timedelta(weeks=4)).isoformat(),
        "available_days": ["sat", "sun", "thu", "tue"],
        "long_run_day": "sun",
    }
    assert (
        Api(validated=False).http.get("/goal-form").json()["profile_validated"] is False
    )


def test_a_goal_too_soon_is_refused_with_the_first_possible_day() -> None:
    api = Api()
    soon = api.http.post("/goals", json=GOAL | {"target_day": "2027-01-10"})
    assert soon.status_code == 422
    assert soon.json()["code"] == "GOAL_TOO_SOON"
    assert soon.json()["data"] == {"first_possible_day": "2027-01-24"}


def test_without_a_validated_profile_no_goal_nor_generation() -> None:
    refused = Api(validated=False).http.post("/goals", json=GOAL)
    assert refused.status_code == 409
    assert refused.json()["code"] == "PROFILE_NOT_VALIDATED"


def test_the_chrono_check_gives_the_realistic_chrono_and_the_limits() -> None:
    api = Api()
    ok = api.http.post("/chrono-check", json=GOAL).json()
    assert ok["alert"] is False and ok["limits"]
    hard = api.http.post("/chrono-check", json=GOAL | {"time_s": 36 * 60}).json()
    assert hard["alert"] and hard["realistic_time_s"] > 36 * 60
    assert hard["record"] == {"distance_m": 10000, "time_s": 2640, "day": "2026-11-27"}
    api.facts.efforts = []
    none = api.http.post("/chrono-check", json=GOAL | {"time_s": 36 * 60}).json()
    assert none["alert"] is False and none["realistic_time_s"] is None


def test_the_plan_state_follows_a_generation_to_a_proposal() -> None:
    api = Api()
    assert api.http.get("/plan-state").json()["card"] == "none"
    goal = api.http.post("/goals", json=GOAL).json()["goal"]["id"]
    plan_id = api.http.post(f"/goals/{goal}/plans").json()["plan_id"]
    state = api.http.get("/plan-state").json()
    assert state["card"] == "generating" and state["generating"]["plan_id"] == plan_id

    api.work(plan_id)
    state = api.http.get("/plan-state").json()
    assert state["card"] == "proposed" and state["proposed_plan_id"] == plan_id

    plan = api.http.get(f"/plans/{plan_id}").json()
    assert plan["status"] == "proposed" and plan["method"] == "daniels"
    assert [w["light"] for w in plan["weeks"]] == [False, False, False, True, False]
    assert plan["weeks"][0]["workouts"][0]["name"] == "Footing 8 km"
    assert plan["stale"] is None


def test_three_guard_failures_show_plan_impossible() -> None:
    api = Api()
    bad = too_long_run(MONDAY, TARGET)
    api.generated(bad, bad, bad)
    failed = api.http.get("/plan-state").json()
    assert failed["card"] == "failed"
    assert failed["failed"]["guard"] is True
    assert failed["failed"]["message"].startswith("Hausse d'une sortie")


def test_a_stop_refuses_the_generation_with_its_date() -> None:
    api = Api()
    goal = api.http.post("/goals", json=GOAL).json()["goal"]["id"]
    api.facts.run_days = [
        RunDay(TODAY - timedelta(days=40), 8000),
        RunDay(TODAY - timedelta(days=3), 8000),
    ]
    refused = api.http.post(f"/goals/{goal}/plans")
    assert refused.status_code == 409
    assert refused.json()["code"] == "STOP_TOO_RECENT"
    assert refused.json()["data"] == {"available_on": "2027-01-07"}
    assert api.jobs.generations == []


def test_refuse_accept_and_stop_through_the_api() -> None:
    api = Api()
    first = api.generated()
    empty = api.http.post(f"/plans/{first}/refusals", json={"instruction": " "})
    assert empty.status_code == 422 and empty.json()["code"] == "INSTRUCTION_EMPTY"
    second = api.http.post(
        f"/plans/{first}/refusals", json={"instruction": "moins de seuil"}
    ).json()["plan_id"]
    api.work(second)
    plan = api.http.get(f"/plans/{second}").json()
    assert plan["instructions"] == ["moins de seuil"] and plan["version"] == 2

    accepted = api.http.post(f"/plans/{second}/acceptance", json={})
    assert accepted.status_code == 200 and accepted.json()["status"] == "active"
    again = api.http.post(f"/plans/{second}/acceptance", json={})
    assert again.status_code == 409 and again.json()["code"] == "PLAN_NOT_PROPOSED"

    state = api.http.get("/plan-state").json()
    assert state["card"] == "active"
    assert state["active"]["today"] is None  # a rest day: the next Séance is shown
    assert state["active"]["next"]["day"] == "2026-12-29"
    assert state["active"]["days_to_goal"] == 35

    stopped = api.http.post(f"/plans/{second}/stop")
    assert stopped.json()["status"] == "cancelled"
    assert api.http.get("/plan-state").json()["card"] == "stopped"


def test_a_workout_shows_its_blocks_and_the_approximate_pace() -> None:
    api = Api()
    plan = api.http.get(f"/plans/{api.generated()}").json()
    easy, threshold = plan["weeks"][0]["workouts"][:2]
    detail = api.http.get(f"/workouts/{easy['id']}").json()
    (block,) = detail["blocks"]
    (step,) = block["steps"]
    assert step["pace"] is None and step["hr_last_zone"] == 2
    assert step["approx_pace"]["display_s_per_km"] > 265
    assert detail["sensations"].startswith("Facile")
    assert detail["is_past"] is False and detail["is_today"] is False

    fast = api.http.get(f"/workouts/{threshold['id']}").json()
    assert [b["steps"][0]["kind"] for b in fast["blocks"]] == [
        "warmup",
        "active",
        "cooldown",
    ]
    assert fast["blocks"][1]["steps"][0]["pace"]["display_s_per_km"] == 265
    missing = api.http.get(f"/workouts/{plan['id']}")
    assert missing.status_code == 404


def test_publication_starts_disabled_and_resync_is_refused() -> None:
    api = Api()
    mark_disabled(api.store, FixedClock(), ATHLETE_ID)
    view = api.http.get("/publication").json()
    assert view["disabled"] is True and view["ok"] is None
    refused = api.http.post("/publication/resync")
    assert (
        refused.status_code == 409 and refused.json()["code"] == "PUBLICATION_DISABLED"
    )


def test_the_ai_cost_of_the_month() -> None:
    api = Api()
    api.generated()
    cost = api.http.get("/ai-cost").json()
    assert cost["calls"] == 1 and cost["budget_eur"] == 10 and cost["alert"] is False


def test_an_epreuve_gets_its_race_seance_from_the_app() -> None:
    """Story 5.1: the goal says it is an Épreuve; the Plan ends with its Séance."""
    api = Api()
    created = api.http.post("/goals", json=GOAL | {"race": True}).json()["goal"]
    assert created["race"] is True
    plan = json.loads(good_plan(MONDAY, TARGET))
    plan["sessions"] = [s for s in plan["sessions"] if s["date"] < TARGET.isoformat()]
    for s in plan["sessions"]:
        if s["date"] >= (TARGET - timedelta(days=6)).isoformat():
            if s["type"] == "threshold":
                s.update(type="easy", volume={"amount": 8000, "unit": "m"})
                s["intensity_ref"] = "Z2"
    started = api.http.post(f"/goals/{created['id']}/plans").json()["plan_id"]
    api.work(started, json.dumps(plan))
    detail = api.http.get(f"/plans/{started}").json()
    workouts = [w for week in detail["weeks"] for w in week["workouts"]]
    last = workouts[-1]
    assert (last["kind"], last["day"]) == ("race", TARGET.isoformat())
