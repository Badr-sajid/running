"""Stories 6.3 and 6.4: « Dernière minute », then a proposal confirmed, refused or
put off; recomputed at confirmation, over at midnight (FR17, FR19, FR20, AD-4)."""

from dataclasses import replace
from datetime import date, datetime, timedelta

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_attachment_answer import TUESDAY, active, first_workout

from running.application.advance_calendar import advance_calendar
from running.application.attachment import attach_runs
from running.application.ports.facts import ReceivedRun
from running.domain.plan import WorkoutStatus
from running.domain.proposal import ProposalStatus
from running.domain.session import SessionType

WEDNESDAY = TUESDAY + timedelta(days=1)


def propose(api, choice: str) -> dict:
    answer = api.http.post("/last-minute", json={"choice": choice})
    assert answer.status_code == 201, answer.json()
    return answer.json()


def pending(api) -> list[dict]:
    return api.http.get("/pending-actions").json()["proposals"]


def confirm(api, proposal: dict, digest: str | None = None):
    return api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": digest or proposal["digest"]},
    )


def stored(api, proposal: dict):
    from uuid import UUID

    return api.store.memory.proposals[UUID(proposal["id"])][1]


def test_the_question_names_the_seance() -> None:
    api = active()
    body = api.http.get("/last-minute").json()
    assert body["workout"]["id"] == str(first_workout(api).id)
    assert body["none_reason"] is None


def test_cancel_is_proposed_with_its_why_and_applied_on_confirm() -> None:
    api = active()
    w = first_workout(api)
    proposal = propose(api, "cancel")
    assert proposal["subject"] == f"{w.snapshot['name']} du mardi 29"
    assert "annulée" in proposal["why"]
    (change,) = proposal["changes"]
    assert (change["day"], change["after_day"]) == (TUESDAY.isoformat(), None)
    assert proposal["expires_on"] == "2026-12-27"
    # Nothing changes before « Confirmer ».
    assert api.store.memory.workouts[w.id].status is WorkoutStatus.PLANNED
    assert [p["id"] for p in pending(api)] == [proposal["id"]]

    sent = api.jobs.publications
    assert confirm(api, proposal).status_code == 204
    cancelled = api.store.memory.workouts[w.id]
    assert cancelled.status is WorkoutStatus.CANCELLED
    assert cancelled.snapshot["cancel_reason"] == "disruption"
    assert api.store.memory.outbox[-1]["operation"] == "delete"
    assert api.jobs.publications == sent + 1
    assert pending(api) == []
    detail = api.http.get(f"/workouts/{w.id}").json()
    assert detail["cancel_reason"] == "Annulée : empêchement."


def test_move_goes_to_the_first_free_day_that_keeps_the_caps() -> None:
    api = active()
    w = first_workout(api)
    proposal = propose(api, "move")
    (change,) = proposal["changes"]
    assert change["after_day"] == WEDNESDAY.isoformat()
    assert "mercredi 30" in proposal["why"]
    assert confirm(api, proposal).status_code == 204
    assert api.store.memory.workouts[w.id].day == WEDNESDAY
    assert api.store.memory.outbox[-1]["operation"] == "upsert"


def test_refuse_leaves_the_plan_unchanged() -> None:
    api = active()
    w = first_workout(api)
    proposal = propose(api, "cancel")
    assert api.http.post(f"/proposals/{proposal['id']}/refusal").status_code == 204
    assert stored(api, proposal).status is ProposalStatus.REFUSED
    assert api.store.memory.workouts[w.id].status is WorkoutStatus.PLANNED
    assert pending(api) == []
    assert confirm(api, proposal).json()["code"] == "PROPOSAL_CLOSED"


def test_decide_later_keeps_it_without_opening_it_again() -> None:
    api = active()
    proposal = propose(api, "cancel")
    assert pending(api)[0]["auto_open"] is True
    assert api.http.post(f"/proposals/{proposal['id']}/later").status_code == 204
    (again,) = pending(api)
    assert (again["id"], again["auto_open"]) == (proposal["id"], False)


def test_after_midnight_it_is_over_and_a_late_confirm_says_so() -> None:
    api = active()
    w = first_workout(api)
    proposal = propose(api, "cancel")
    p = stored(api, proposal)
    yesterday = p.proposed_on - timedelta(days=1)
    api.store.memory.proposals[p.id] = (ATHLETE_ID, replace(p, proposed_on=yesterday))
    assert pending(api) == []
    late = confirm(api, proposal)
    assert (late.status_code, late.json()["code"]) == (409, "PROPOSAL_EXPIRED")
    assert api.store.memory.workouts[w.id].status is WorkoutStatus.PLANNED
    assert stored(api, proposal).status is ProposalStatus.EXPIRED


def test_advance_calendar_closes_the_ones_of_yesterday() -> None:
    api = active()
    proposal = propose(api, "cancel")
    p = stored(api, proposal)
    api.store.memory.proposals[p.id] = (
        ATHLETE_ID,
        replace(p, proposed_on=date(2026, 12, 26)),
    )
    advance_calendar(api.store, FixedClock(), ATHLETE_ID)
    assert stored(api, proposal).status is ProposalStatus.EXPIRED


def test_a_plan_changed_since_shows_the_new_proposal_before_applying() -> None:
    api = active()
    w = first_workout(api)
    proposal = propose(api, "move")
    # Another Séance takes the Wednesday in the meantime.
    memory = api.store.memory
    other = next(x for x in memory.workouts.values() if x.day == TUESDAY + timedelta(2))
    memory.workouts[other.id] = replace(other, day=WEDNESDAY)
    stale = confirm(api, proposal)
    assert (stale.status_code, stale.json()["code"]) == (409, "PROPOSAL_STALE")
    assert memory.workouts[w.id].day == TUESDAY
    (fresh,) = pending(api)
    assert fresh["digest"] != proposal["digest"]
    assert fresh["changes"][0]["after_day"] != WEDNESDAY.isoformat()
    assert confirm(api, fresh).status_code == 204


def test_a_new_one_replaces_the_open_one() -> None:
    api = active()
    first = propose(api, "cancel")
    second = propose(api, "move")
    assert [p["id"] for p in pending(api)] == [second["id"]]
    assert stored(api, first).status is ProposalStatus.REPLACED


def test_nothing_is_proposed_for_the_race() -> None:
    api = active()
    w = first_workout(api)
    memory = api.store.memory
    memory.workouts[w.id] = replace(memory.workouts[w.id], kind=SessionType.RACE)
    body = api.http.get("/last-minute").json()
    assert body["workout"] is None and "Épreuve" in body["none_reason"]
    refused = api.http.post("/last-minute", json={"choice": "cancel"})
    assert refused.json()["code"] == "NOTHING_TO_PROPOSE"


def test_a_ressenti_waiting_goes_before_any_proposal() -> None:
    api = active()
    propose(api, "cancel")
    day = datetime(2026, 12, 28, 18, 30)  # a Course libre, no Séance that day
    api.facts.received = [ReceivedRun("i90", day, 5000, 1700)]
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)
    body = api.http.get("/pending-actions").json()
    assert body["attachments"] and body["proposals"] == []


def test_stopping_the_plan_makes_its_proposals_moot() -> None:
    api = active()
    proposal = propose(api, "cancel")
    plan_id = first_workout(api).plan_id
    assert api.http.post(f"/plans/{plan_id}/stop").status_code == 200
    assert stored(api, proposal).status is ProposalStatus.OBSOLETE
