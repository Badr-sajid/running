"""Stories 7.3 and 7.4: « Revoir le plan », read, then applied to the same Plan."""

from dataclasses import replace
from datetime import timedelta
from uuid import UUID

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_attachment_answer import active, first_workout
from unit.test_plan_generation import INPUT

from running.application import revision
from running.application.plan_generation import facts_text
from running.application.plans import stop_plan
from running.application.ports.llm import LlmUnavailable
from running.domain.plan import PlanStatus, WorkoutStatus


def current_id(api) -> str:
    return api.http.get("/plan-state").json()["active"]["plan_id"]


def revised(api) -> str:
    started = api.http.post("/revisions")
    assert started.status_code == 202, started.json()
    rev = started.json()["plan_id"]
    api.work(rev)
    return rev


def record(api, plan_id: str):
    return api.store.memory.plans[UUID(plan_id)][1]


def test_a_revision_is_generated_while_the_plan_goes_on() -> None:
    api = active()
    plan_id = current_id(api)
    started = api.http.post("/revisions").json()
    state = api.http.get("/plan-state").json()
    assert state["card"] == "active" and state["active"]["plan_id"] == plan_id
    assert state["revision"]["status"] == "generating"
    api.work(started["plan_id"])
    state = api.http.get("/plan-state").json()
    assert state["card"] == "active"
    assert state["revision"] == {
        "plan_id": started["plan_id"],
        "status": "proposed",
        "error_message": None,
    }
    jobs = len(api.jobs.generations)
    again = api.http.post("/revisions").json()
    assert again["plan_id"] == started["plan_id"]  # opened again
    assert len(api.jobs.generations) == jobs  # no LLM


def test_the_seances_changed_by_hand_it_does_not_keep_are_named() -> None:
    api = active()
    w = first_workout(api)
    api.store.memory.workouts[w.id] = replace(
        w, snapshot={**w.snapshot, "athlete_edits": 1}
    )
    rev = revised(api)
    shown = api.http.get(f"/plans/{rev}").json()
    assert shown["revises_id"] == current_id(api)
    assert shown["not_kept"] == ["Footing 8 km du mardi 29"]
    assert shown["stale"] is None


def test_accepted_it_replaces_the_coming_seances_of_the_same_plan() -> None:
    api = active()
    plan_id = current_id(api)
    old = {w.id for w in api.store.memory.workouts.values()}
    sent = len(api.store.memory.outbox)
    rev = revised(api)
    accepted = api.http.post(f"/plans/{rev}/acceptance", json={})
    assert accepted.status_code == 200, accepted.json()
    assert accepted.json()["id"] == plan_id and accepted.json()["status"] == "active"
    mine = [w for w in api.store.memory.workouts.values() if str(w.plan_id) == plan_id]
    gone = [w for w in mine if w.id in old]
    new = [w for w in mine if w.id not in old]
    assert gone and {w.snapshot["cancel_reason"] for w in gone} == {"revised"}
    assert new and {w.status for w in new} == {WorkoutStatus.PLANNED}
    listed = [s["id"] for week in accepted.json()["weeks"] for s in week["workouts"]]
    assert not {str(w.id) for w in gone} & set(listed)  # not counted, not shown
    operations = [o["operation"] for o in api.store.memory.outbox[sent:]]
    assert operations.count("delete") == len(gone)
    assert operations.count("upsert") == len(new)
    assert record(api, rev).status is PlanStatus.REPLACED
    with api.store.transaction() as tx:
        assert revision.applied(tx, ATHLETE_ID, UUID(plan_id)) == 1
    assert api.http.get("/plan-state").json()["revision"] is None


def test_changed_since_it_is_no_longer_up_to_date() -> None:
    api = active()
    rev = revised(api)
    w = first_workout(api)
    cancelled = api.http.post(f"/workouts/{w.id}/cancellation")
    assert cancelled.status_code == 200, cancelled.json()
    shown = api.http.get(f"/plans/{rev}").json()
    assert shown["stale"]["code"] == "PLAN_CHANGED"
    refused = api.http.post(f"/plans/{rev}/acceptance", json={})
    assert (refused.status_code, refused.json()["code"]) == (409, "PLAN_STALE")


def test_regenerated_after_a_change_it_is_up_to_date_and_can_be_accepted() -> None:
    api = active()
    rev = revised(api)
    w = first_workout(api)
    assert api.http.post(f"/workouts/{w.id}/cancellation").status_code == 200
    again = api.http.post(f"/plans/{rev}/regenerations")
    assert again.status_code == 202, again.json()
    nxt = again.json()["plan_id"]
    api.work(nxt)
    assert api.http.get(f"/plans/{nxt}").json()["stale"] is None
    accepted = api.http.post(f"/plans/{nxt}/acceptance", json={})
    assert accepted.status_code == 200, accepted.json()


def test_refused_with_a_consigne_the_next_one_is_still_a_revision() -> None:
    api = active()
    rev = revised(api)
    again = api.http.post(
        f"/plans/{rev}/refusals", json={"instruction": "moins de seuil"}
    )
    assert again.status_code == 202, again.json()
    nxt = record(api, again.json()["plan_id"])
    assert str(nxt.revises_id) == current_id(api)
    assert nxt.instructions == ("moins de seuil",)


def test_keeping_the_current_plan_changes_nothing() -> None:
    api = active()
    before = dict(api.store.memory.workouts)
    rev = revised(api)
    assert api.http.post(f"/plans/{rev}/abandon").status_code in (200, 204)
    assert api.http.get("/plan-state").json()["revision"] is None
    kept = {k: v for k, v in api.store.memory.workouts.items() if k in before}
    assert kept == before


def test_a_failed_revision_shows_its_cause_then_back_to_the_plan() -> None:
    api = active()
    started = api.http.post("/revisions").json()["plan_id"]
    unavailable = LlmUnavailable("TIMEOUT", "no answer")
    api.work(started, *(unavailable for _ in range(3)))
    state = api.http.get("/plan-state").json()
    assert state["card"] == "active" and state["failed"] is None
    assert state["revision"]["status"] == "failed"
    assert state["revision"]["error_message"]
    assert api.http.post(f"/revisions/{started}/back").status_code == 204
    assert api.http.get("/plan-state").json()["revision"] is None


def test_under_4_weeks_neither_light_week_nor_intensity_band() -> None:
    near = replace(INPUT, revision=True, today=INPUT.goal.target_day - timedelta(20))
    assert near.short_revision
    assert not replace(near, revision=False).short_revision
    assert "pas de semaine allégée" in facts_text(near)
    assert "Révision" in facts_text(replace(INPUT, revision=True))
    assert "Révision" not in facts_text(INPUT)


def test_stopped_during_the_generation_the_revision_is_abandoned() -> None:
    api = active()
    plan_id = current_id(api)
    rev = api.http.post("/revisions").json()["plan_id"]
    stop_plan(api.store, api.jobs, FixedClock(), ATHLETE_ID, UUID(plan_id))
    api.work(rev)
    assert record(api, rev).status is PlanStatus.ABANDONED
    assert api.http.get("/plan-state").json()["card"] != "proposed"


def test_a_revision_waiting_goes_with_its_stopped_plan() -> None:
    api = active()
    plan_id = current_id(api)
    rev = revised(api)
    stop_plan(api.store, api.jobs, FixedClock(), ATHLETE_ID, UUID(plan_id))
    assert record(api, rev).status is PlanStatus.ABANDONED
