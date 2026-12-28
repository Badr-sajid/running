"""Story 7.1: « Blessé », the answer to one question decides (FR17, AD-21)."""

from support.fake_athletes import ATHLETE_ID
from unit.test_api_attachment_answer import active
from unit.test_api_sick import by_day, day, ran_before

from running.domain.plan import PlanStatus, WorkoutStatus
from running.domain.proposal import ProposalStatus

PATHOLOGIES = ("tendin", "fracture", "entorse", "périostite", "diagnostic", "lésion")


def declare(api, severity: str) -> dict:
    answer = api.http.post("/injury", json={"severity": severity})
    assert answer.status_code == 201, answer.json()
    return answer.json()


def confirm(api, proposal: dict) -> None:
    done = api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    assert done.status_code == 204, done.json()


def the_plan(api):
    (plan,) = [p for a, p in api.store.memory.plans.values() if a == ATHLETE_ID]
    return plan


def test_one_question_with_the_criteria_of_each_answer() -> None:
    api = active()
    body = api.http.get("/injury").json()
    assert [level["label"] for level in body["levels"]] == [
        "Forte ou gênante",
        "Légère",
        "Autre",
    ]
    assert all(level["criteria"] for level in body["levels"])
    texts = " ".join(lv["criteria"] for lv in body["levels"]) + body["consult"]
    assert not any(word in texts.lower() for word in PATHOLOGIES)


def test_light_reduces_by_30_percent_without_intensity_for_7_days() -> None:
    api = active()
    ran_before(api)
    proposal = declare(api, "light")
    assert proposal["ends_on"] == day(6)
    assert "jusqu'au samedi 2" in proposal["why"]
    changes = by_day(proposal)
    assert changes[day(2)]["after_distance_m"] == 5600  # Tuesday 8 km
    assert changes[day(4)]["after_name"].startswith("Footing")  # threshold: no more
    assert day(7) not in changes  # Sunday 3: after the 7 days
    confirm(api, proposal)
    assert the_plan(api).status is PlanStatus.ACTIVE


def test_serious_suspends_the_plan_and_removes_the_coming_seances() -> None:
    api = active()
    ran_before(api)
    proposal = declare(api, "serious")
    assert "Consulte" in proposal["why"] and proposal["ends_on"] is None
    assert not any(word in proposal["why"].lower() for word in PATHOLOGIES)
    sent = len(api.store.memory.outbox)
    confirm(api, proposal)
    assert the_plan(api).status is PlanStatus.SUSPENDED
    coming = [
        w for w in api.store.memory.workouts.values() if w.day.isoformat() >= day(0)
    ]
    assert {w.status for w in coming} == {WorkoutStatus.CANCELLED}
    assert {w.snapshot["cancel_reason"] for w in coming} == {"suspended"}
    deletes = api.store.memory.outbox[sent:]
    assert len(deletes) == len(coming)
    assert {d["operation"] for d in deletes} == {"delete"}


def test_other_lets_suspend_or_stop() -> None:
    api = active()
    ran_before(api)
    proposal = declare(api, "suspend")
    assert "Consulte" not in proposal["why"]
    confirm(api, proposal)
    plan = the_plan(api)
    assert plan.status is PlanStatus.SUSPENDED
    stopped = api.http.post(f"/plans/{plan.id}/stop")
    assert stopped.status_code == 200, stopped.json()
    assert the_plan(api).status is PlanStatus.CANCELLED


def test_a_new_declaration_replaces_the_one_in_progress() -> None:
    api = active()
    ran_before(api)
    first = declare(api, "light")
    second = declare(api, "serious")
    memory = api.store.memory.proposals
    statuses = {str(p.id): p.status for _, p in memory.values()}
    assert statuses[first["id"]] is not ProposalStatus.OPEN
    assert statuses[second["id"]] is ProposalStatus.OPEN


def test_a_suspended_plan_gets_no_other_imprevu() -> None:
    api = active()
    ran_before(api)
    confirm(api, declare(api, "serious"))
    again = api.http.post("/injury", json={"severity": "light"})
    assert (again.status_code, again.json()["code"]) == (409, "NOTHING_TO_PROPOSE")
