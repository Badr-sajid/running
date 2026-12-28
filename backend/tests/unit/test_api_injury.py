"""Story 7.1: « Blessé », the answer to one question decides (FR17, AD-21)."""

from dataclasses import replace
from datetime import timedelta

from support.fake_athletes import ATHLETE_ID, NOW, FixedClock
from unit.test_api_attachment_answer import active
from unit.test_api_sick import by_day, day, ran_before

from running.application.advance_calendar import advance_calendar
from running.application.disruption import illness, serious_injury
from running.application.ports.llm import LlmUnavailable
from running.domain.parameters import Parameters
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
    (plan,) = [
        p
        for a, p in api.store.memory.plans.values()
        if a == ATHLETE_ID and p.revises_id is None
    ]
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


# --- Story 7.2: a Plan in pause ---


def suspended(api, severity: str = "serious") -> dict:
    ran_before(api)
    confirm(api, declare(api, severity))
    return api.http.get("/plan-state").json()


def test_the_accueil_says_plan_en_pause_and_why_without_a_seance() -> None:
    state = suspended(active())
    assert state["card"] == "suspended" and state["active"] is None
    assert state["suspended"]["reason"] == "Blessure : douleur forte ou gênante."
    assert state["suspended"]["since"] == day(0)
    assert "Consulte" in state["suspended"]["consult"]
    assert state["stopped_plan_id"] is None


def test_a_pause_by_choice_reminds_nothing() -> None:
    state = suspended(active(), "suspend")
    assert state["suspended"]["reason"] == "Mis en pause par toi."
    assert state["suspended"]["consult"] is None


def test_a_generation_during_the_injury_is_told_about_it() -> None:
    api = active()
    suspended(api)
    with api.store.transaction() as tx:
        text = illness(tx, FixedClock(), ATHLETE_ID, Parameters())
    assert text is not None and "Plan en pause" in text
    assert "diagnostic" in text  # « sans diagnostic »: an instruction, not one


def test_a_light_injury_is_told_until_its_end() -> None:
    api = active()
    ran_before(api)
    confirm(api, declare(api, "light"))
    with api.store.transaction() as tx:
        text = illness(tx, FixedClock(), ATHLETE_ID, Parameters())
    assert text is not None and f"jusqu'au {day(6)}" in text


class Later:
    def now(self):
        return NOW + timedelta(days=40)  # past the Objectif's date


def test_past_its_date_the_plan_in_pause_is_cancelled_and_the_accueil_says_so() -> None:
    api = active()
    suspended(api)
    assert advance_calendar(api.store, Later(), ATHLETE_ID) == 1
    assert the_plan(api).status is PlanStatus.CANCELLED
    state = api.http.get("/plan-state").json()
    assert state["card"] == "stopped" and state["stopped_expired"] is True
    assert advance_calendar(api.store, Later(), ATHLETE_ID) == 0


# --- Story 7.5: « Reprendre » ---


def resumed(api) -> str:
    started = api.http.post("/revisions")
    assert started.status_code == 202, started.json()
    api.work(started.json()["plan_id"])
    return started.json()["plan_id"]


def test_reprendre_proposes_a_new_version_of_the_same_plan_to_read() -> None:
    api = active()
    suspended(api)
    rev = resumed(api)
    shown = api.http.get(f"/plans/{rev}").json()
    assert shown["resuming"] is True and shown["revises_id"] == str(the_plan(api).id)
    assert api.http.get("/plan-state").json()["card"] == "suspended"
    again = api.http.post("/revisions").json()
    assert again["plan_id"] == rev  # opened again, no new call


def test_accepted_the_plan_is_active_again_and_the_injury_closed() -> None:
    api = active()
    suspended(api)
    rev = resumed(api)
    accepted = api.http.post(f"/plans/{rev}/acceptance", json={})
    assert accepted.status_code == 200, accepted.json()
    assert the_plan(api).status is PlanStatus.ACTIVE
    state = api.http.get("/plan-state").json()
    assert state["card"] == "active" and state["suspended"] is None
    with api.store.transaction() as tx:
        assert not serious_injury(tx, ATHLETE_ID)
    coming = [
        w
        for w in api.store.memory.workouts.values()
        if w.plan_id == the_plan(api).id and w.status is WorkoutStatus.PLANNED
    ]
    assert coming


def test_not_now_or_a_failure_keeps_the_plan_in_pause() -> None:
    api = active()
    suspended(api)
    rev = resumed(api)
    assert api.http.post(f"/plans/{rev}/abandon").status_code in (200, 204)
    assert the_plan(api).status is PlanStatus.SUSPENDED
    failed = api.http.post("/revisions").json()["plan_id"]
    api.work(failed, *(LlmUnavailable("TIMEOUT", "no answer") for _ in range(3)))
    assert api.http.post(f"/revisions/{failed}/back").status_code == 204
    assert the_plan(api).status is PlanStatus.SUSPENDED


def test_after_14_days_without_a_run_the_resumption_is_in_mode_reprise() -> None:
    api = active()
    suspended(api)
    api.facts.run_days = [
        r for r in api.facts.run_days if r.day < NOW.date() - timedelta(20)
    ]
    started = api.http.post("/revisions")
    assert started.status_code == 202, started.json()  # story 7.6
    assert record_of(api, started.json()["plan_id"]).recovery is not None


def record_of(api, plan_id: str):
    return next(p for _, p in api.store.memory.plans.values() if str(p.id) == plan_id)


# --- Story 7.7: a date too close after a break ---


def goal_in(api, days: int) -> None:
    """The Objectif of the Plan, moved to `days` from today."""
    plan = the_plan(api)
    athlete, goal = api.store.memory.goals[plan.goal_id]
    target = NOW.date() + timedelta(days)
    api.store.memory.goals[plan.goal_id] = (
        athlete,
        replace(goal, goal=replace(goal.goal, target_day=target)),
    )


def stopped_running(api) -> None:
    api.facts.run_days = [
        r for r in api.facts.run_days if r.day < NOW.date() - timedelta(15)
    ]


def test_under_4_weeks_after_a_break_no_generation_but_why() -> None:
    api = active()
    suspended(api)
    stopped_running(api)
    goal_in(api, 27)
    jobs = len(api.jobs.generations)
    refused = api.http.post("/revisions")
    assert (refused.status_code, refused.json()["code"]) == (409, "RECOVERY_TOO_LATE")
    assert "jours sans courir" in refused.json()["detail"]
    assert "nouvel objectif" in refused.json()["detail"]
    assert len(api.jobs.generations) == jobs


def test_exactly_4_weeks_the_reprise_is_possible() -> None:
    api = active()
    suspended(api)
    stopped_running(api)
    goal_in(api, 28)
    assert api.http.post("/revisions").status_code == 202


def test_a_reprise_become_too_late_is_refused_with_the_same_explanation() -> None:
    api = active()
    suspended(api)
    stopped_running(api)
    goal_in(api, 28)
    rev = api.http.post("/revisions").json()["plan_id"]
    pending = record_of(api, rev)
    api.store.memory.plans[pending.id] = (
        ATHLETE_ID,
        replace(pending, status=PlanStatus.PROPOSED),
    )
    goal_in(api, 27)
    refused = api.http.post(f"/plans/{rev}/acceptance", json={})
    assert (refused.status_code, refused.json()["code"]) == (409, "RECOVERY_TOO_LATE")
    assert the_plan(api).status is PlanStatus.SUSPENDED
