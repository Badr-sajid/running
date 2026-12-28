"""Story 4.11: cancel a Séance to come; a run that arrived first wins (FR17)."""

from datetime import datetime

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_attachment_answer import active, first_workout

from running.application.attachment import attach_runs
from running.application.ports.facts import ReceivedRun
from running.domain.attachment import AttachmentStatus
from running.domain.plan import WorkoutStatus


def test_a_seance_to_come_is_cancelled_and_removed_from_the_watch() -> None:
    api = active()
    w = first_workout(api)
    assert api.http.get(f"/workouts/{w.id}").json()["can_cancel"] is True
    sent = api.jobs.publications

    answer = api.http.post(f"/workouts/{w.id}/cancellation")

    assert answer.status_code == 200
    body = answer.json()
    assert (body["status"], body["can_cancel"]) == ("cancelled", False)
    assert body["cancel_reason"] == "Annulée par toi."
    assert api.store.memory.workouts[w.id].status is WorkoutStatus.CANCELLED
    deletes = [o for o in api.store.memory.outbox if o["operation"] == "delete"]
    assert [o["workout_id"] for o in deletes] == [w.id]
    assert api.jobs.publications == sent + 1
    # A double tap changes nothing.
    assert api.http.post(f"/workouts/{w.id}/cancellation").status_code == 200
    assert len([o for o in api.store.memory.outbox if o["operation"] == "delete"]) == 1


def test_a_run_arrived_in_the_meantime_refuses_the_cancellation() -> None:
    api = active()
    w = first_workout(api)
    day = datetime(w.day.year, w.day.month, w.day.day, 7, 0)
    api.facts.received = [ReceivedRun("i80", day, w.distance_m, 2700)]
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)

    refused = api.http.post(f"/workouts/{w.id}/cancellation")
    assert (refused.status_code, refused.json()["code"]) == (
        409,
        "WORKOUT_NOT_CANCELLABLE",
    )
    assert api.http.get(f"/workouts/{w.id}").json()["status"] == "done"


def test_a_run_on_the_day_of_a_cancelled_seance_is_a_course_libre() -> None:
    api = active()
    w = first_workout(api)
    api.http.post(f"/workouts/{w.id}/cancellation")
    day = datetime(w.day.year, w.day.month, w.day.day, 18, 0)
    api.facts.received = [ReceivedRun("i81", day, w.distance_m, 2700)]
    attach_runs(api.store, api.facts, FixedClock(), ATHLETE_ID)
    (a,) = api.store.memory.attachments.values()
    assert (a.status, a.workout_id) == (AttachmentStatus.UNPLANNED, None)


def test_the_race_cannot_be_cancelled_alone() -> None:
    from dataclasses import replace

    from running.domain.session import SessionType

    api = active()
    w = first_workout(api)
    memory = api.store.memory
    memory.workouts[w.id] = replace(memory.workouts[w.id], kind=SessionType.RACE)
    detail = api.http.get(f"/workouts/{w.id}").json()
    assert (detail["kind"], detail["can_cancel"]) == ("race", False)
    refused = api.http.post(f"/workouts/{w.id}/cancellation")
    assert refused.json()["code"] == "WORKOUT_NOT_CANCELLABLE"
