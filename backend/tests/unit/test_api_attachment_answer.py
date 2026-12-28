"""Story 4.3: one question when the app hesitates, before the Ressenti (FR11)."""

from datetime import date, datetime

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_epic3 import Api

from running.application.attachment import attach_runs
from running.application.ports.facts import ReceivedRun
from running.domain.plan import WorkoutStatus

TUESDAY = date(2026, 12, 29)  # the first Séance of the plan


def active() -> Api:
    api = Api()
    plan_id = api.generated()
    assert api.http.post(f"/plans/{plan_id}/acceptance", json={}).status_code == 200
    return api


def first_workout(api: Api):
    return next(w for w in api.store.memory.workouts.values() if w.day == TUESDAY)


def ran(api: Api, at: datetime, metres: int) -> dict:
    api.facts.received = [ReceivedRun("i60", at, metres, metres // 3)]
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)
    return api.http.get("/pending-actions").json()


def test_a_run_the_day_after_asks_about_yesterday_then_the_feeling() -> None:
    api = active()
    w = first_workout(api)
    pending = ran(api, datetime(2026, 12, 30, 18, 0), w.distance_m)
    assert pending["feelings"] == []
    (question,) = pending["attachments"]
    assert (question["workout_id"], question["reason"]) == (str(w.id), "day_before")
    assert question["workout_day"] == TUESDAY.isoformat()

    answer = api.http.post("/attachments/i60/answer", json={"yes": True})
    assert answer.json()["status"] == "confirmed"
    assert api.store.memory.workouts[w.id].status is WorkoutStatus.DONE

    pending = api.http.get("/pending-actions").json()
    assert pending["attachments"] == []
    assert [f["icu_activity_id"] for f in pending["feelings"]] == ["i60"]
    assert pending["feelings"][0]["workout_name"] == w.snapshot["name"]


def test_tomorrows_seance_done_today_leaves_the_calendar() -> None:
    api = active()
    w = first_workout(api)
    sent_before = api.jobs.publications
    (question,) = ran(api, datetime(2026, 12, 28, 18, 0), w.distance_m)["attachments"]
    assert question["reason"] == "day_after"

    api.http.post("/attachments/i60/answer", json={"yes": True})

    deletes = [o for o in api.store.memory.outbox if o["operation"] == "delete"]
    assert [o["workout_id"] for o in deletes] == [w.id]
    assert api.jobs.publications == sent_before + 1


def test_no_keeps_the_seance_and_the_run_is_a_course_libre() -> None:
    api = active()
    w = first_workout(api)
    ran(api, datetime(2026, 12, 30, 18, 0), w.distance_m)

    answer = api.http.post("/attachments/i60/answer", json={"yes": False})
    assert answer.json()["status"] == "rejected"
    again = api.http.post("/attachments/i60/answer", json={"yes": True})
    assert again.json()["status"] == "rejected"  # answered once for good
    assert api.store.memory.workouts[w.id].status is WorkoutStatus.PLANNED
    (feeling,) = api.http.get("/pending-actions").json()["feelings"]
    assert feeling["workout_name"] is None  # shown as « Course libre »


def test_a_much_shorter_run_of_the_day_is_asked_about() -> None:
    api = active()
    w = first_workout(api)
    (question,) = ran(api, datetime(2026, 12, 29, 7, 0), w.distance_m // 3)[
        "attachments"
    ]
    assert question["reason"] == "short"


def test_the_feeling_waits_for_the_answer() -> None:
    api = active()
    w = first_workout(api)
    ran(api, datetime(2026, 12, 30, 18, 0), w.distance_m)
    refused = api.http.post(
        "/feelings", json={"icu_activity_id": "i60", "value": "easy"}
    )
    assert refused.status_code == 409
    assert refused.json()["code"] == "ATTACHMENT_PENDING"
