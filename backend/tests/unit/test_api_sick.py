"""Story 6.5: « Malade », a protocol by days from the declaration (FR17, FR19)."""

from dataclasses import replace
from datetime import date, datetime, time, timedelta

from support.fake_athletes import ATHLETE_ID, FixedClock
from support.llm import history
from unit.test_api_attachment_answer import TUESDAY, active, first_workout
from unit.test_api_epic3 import MONDAY
from unit.test_plan_generation import INPUT

from running.application.disruption import illness
from running.application.plan_generation import facts_text
from running.application.ports.facts import ReceivedRun
from running.domain.parameters import Parameters
from running.domain.plan import WorkoutStatus
from running.domain.session import SessionType

J0 = date(2026, 12, 27)  # the fixture's today, a Sunday


def day(n: int) -> str:
    return (J0 + timedelta(days=n)).isoformat()


def ran_before(api) -> None:
    """The runs of the weeks before, as received: the cap's references."""
    api.facts.received = [
        ReceivedRun(f"h{n}", datetime.combine(r.day, time(18)), r.distance_m, 0)
        for n, r in enumerate(history(MONDAY))
    ]


def declare(api, fever: bool, today_choice: str | None = None) -> dict:
    answer = api.http.post("/sick", json={"fever": fever, "today_choice": today_choice})
    assert answer.status_code == 201, answer.json()
    return answer.json()


def by_day(proposal: dict) -> dict[str, dict]:
    return {c["day"]: c for c in proposal["changes"]}


def test_the_alarm_signs_come_first_and_no_text_diagnoses() -> None:
    api = active()
    ran_before(api)
    body = api.http.get("/sick").json()
    assert "médecin" in body["alarm_signs"]
    proposal = declare(api, fever=True)
    for word in ("grippe", "covid", "rhume", "angine", "diagnostic"):
        assert word not in proposal["why"].lower()


def test_fever_cancels_to_j4_then_steps_48h_apart_back_to_normal_at_j10() -> None:
    api = active()
    ran_before(api)
    proposal = declare(api, fever=True)
    assert proposal["ends_on"] == day(9)
    assert "retour à la normale le mercredi 6" in proposal["why"]
    changes = by_day(proposal)
    assert changes[day(2)]["after_day"] is None  # Tuesday 29, in the rest
    assert changes[day(4)]["after_day"] is None  # Thursday 31
    first_step = changes[day(6)]  # Saturday 2: half, as a footing
    assert (first_step["after_distance_m"], first_step["name"]) == (
        3500,
        "Footing 7 km",
    )
    assert changes[day(7)]["after_day"] is None  # Sunday 3: under 48 h
    assert changes[day(9)]["after_distance_m"] == 6000  # Tuesday 5: three quarters
    assert day(11) not in changes  # Thursday 7: the normal again

    sent = api.jobs.publications
    confirmed = api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    assert confirmed.status_code == 204
    memory = api.store.memory
    tuesday = first_workout(api)
    assert memory.workouts[tuesday.id].status is WorkoutStatus.CANCELLED
    assert memory.workouts[tuesday.id].snapshot["cancel_reason"] == "sick"
    saturday = next(w for w in memory.workouts.values() if w.day.isoformat() == day(6))
    assert (saturday.kind, saturday.volume.amount) == (SessionType.EASY, 3500)
    assert api.jobs.publications == sent + 1


def test_above_the_neck_shortens_today_by_a_third_then_endurance_until_j5() -> None:
    api = active()
    ran_before(api)
    memory = api.store.memory
    tuesday = first_workout(api)
    memory.workouts[tuesday.id] = replace(memory.workouts[tuesday.id], day=J0)
    assert api.http.get("/sick").json()["today"]["id"] == str(tuesday.id)
    proposal = declare(api, fever=False, today_choice="shorten")
    assert proposal["ends_on"] == day(4)
    changes = by_day(proposal)
    assert changes[day(0)]["after_distance_m"] == 5400  # 8 km less a third
    threshold = changes[day(4)]  # Thursday 31: endurance only
    assert threshold["after_name"].startswith("Footing")
    assert day(6) not in changes  # Saturday 2: J6, the normal again

    cancel = declare(api, fever=False, today_choice="cancel")
    assert by_day(cancel)[day(0)]["after_day"] is None


def test_a_new_declaration_replaces_the_open_one() -> None:
    api = active()
    ran_before(api)
    first = declare(api, fever=False)
    second = declare(api, fever=True)
    pending = api.http.get("/pending-actions").json()["proposals"]
    assert [p["id"] for p in pending] == [second["id"]]
    assert first["id"] != second["id"]


def test_an_illness_on_the_race_can_cancel_it() -> None:
    api = active()
    ran_before(api)
    memory = api.store.memory
    thursday = next(w for w in memory.workouts.values() if w.day.isoformat() == day(4))
    memory.workouts[thursday.id] = replace(thursday, kind=SessionType.RACE)
    proposal = declare(api, fever=False)
    assert by_day(proposal)[day(4)]["after_day"] is None


def test_a_generation_during_the_illness_follows_the_protocol() -> None:
    api = active()
    ran_before(api)
    proposal = declare(api, fever=True)
    api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    with api.store.transaction() as tx:
        line = illness(tx, FixedClock(), ATHLETE_ID, Parameters())
    assert line is not None and "aucune séance jusqu'au 2026-12-31" in line
    text = facts_text(replace(INPUT, illness=line))
    assert "Imprévu en cours (maladie ou blessure)" in text
    assert TUESDAY.isoformat() not in line
