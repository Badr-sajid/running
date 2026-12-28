"""Story 6.1: move a Séance, judged by the server with the same guards (FR22)."""

from dataclasses import replace
from datetime import date, timedelta

from unit.test_api_attachment_answer import TUESDAY, active, first_workout
from unit.test_api_epic3 import MONDAY, TARGET

from running.domain.plan import WorkoutStatus
from running.domain.session import SessionType


def options(api, w, week: date | None = None) -> dict:
    query = f"?week={week.isoformat()}" if week else ""
    answer = api.http.get(f"/workouts/{w.id}/move-options{query}")
    assert answer.status_code == 200, answer.json()
    return answer.json()


def by_day(body: dict) -> dict[str, dict]:
    return {d["day"]: d for d in body["days"]}


def workout_on(api, day: date):
    return next(w for w in api.store.memory.workouts.values() if w.day == day)


def test_the_server_gives_the_week_with_each_day_judged() -> None:
    api = active()
    w = first_workout(api)
    assert api.http.get(f"/workouts/{w.id}").json()["can_edit"] is True
    body = options(api, w)
    assert body["week"] == MONDAY.isoformat()
    assert body["previous_week"] == (MONDAY - timedelta(weeks=1)).isoformat()
    assert body["next_week"] == (MONDAY + timedelta(weeks=1)).isoformat()
    days = by_day(body)
    assert days[TUESDAY.isoformat()]["state"] == "current"
    thursday = days[(MONDAY + timedelta(days=3)).isoformat()]
    assert (thursday["state"], thursday["reason"]) == ("disabled", "Déjà une Séance")
    wednesday = days[(MONDAY + timedelta(days=2)).isoformat()]
    assert wednesday["state"] == "possible"
    assert wednesday["judged"]["blocking"] == []
    assert any("jour non disponible" in i for i in wednesday["judged"]["infos"])


def test_past_today_and_the_goal_date_are_greyed_with_their_reason() -> None:
    api = active()
    w = first_workout(api)
    before = by_day(options(api, w, MONDAY - timedelta(weeks=1)))
    assert before[(MONDAY - timedelta(days=1)).isoformat()]["reason"] == "Aujourd'hui"
    assert before[(MONDAY - timedelta(days=2)).isoformat()]["reason"] == "Jour passé"
    last = options(api, w, TARGET)
    assert last["next_week"] is None
    assert by_day(last)[TARGET.isoformat()]["reason"] == "Date de l'Objectif"
    # Asked too far, the week is brought back within the Plan.
    assert options(api, w, TARGET + timedelta(weeks=8))["week"] == last["week"]


def test_a_move_is_saved_and_republished_without_a_duplicate() -> None:
    api = active()
    w = first_workout(api)
    wednesday = MONDAY + timedelta(days=2)
    sent = api.jobs.publications
    answer = api.http.post(
        f"/workouts/{w.id}/move", json={"day": wednesday.isoformat()}
    )
    assert answer.status_code == 200, answer.json()
    body = answer.json()
    assert body["workout"]["day"] == wednesday.isoformat()
    assert any("jour non disponible" in i for i in body["judged"]["infos"])
    moved = api.store.memory.workouts[w.id]
    assert moved.day == wednesday and moved.snapshot["athlete_edits"] == 1
    upserts = [o for o in api.store.memory.outbox if o["workout_id"] == w.id]
    assert upserts[-1]["operation"] == "upsert"
    assert api.jobs.publications == sent + 1


def test_a_safety_cap_crossed_blocks_and_names_the_gap() -> None:
    api = active()
    w = first_workout(api)
    memory = api.store.memory
    memory.workouts[w.id] = replace(memory.workouts[w.id], distance_m=15000)
    wednesday = (MONDAY + timedelta(days=2)).isoformat()
    day = by_day(options(api, w))[wednesday]
    assert day["judged"]["blocking"] and "km" in day["judged"]["blocking"][0]
    refused = api.http.post(f"/workouts/{w.id}/move", json={"day": wednesday})
    assert (refused.status_code, refused.json()["code"]) == (409, "MOVE_REFUSED")
    assert memory.workouts[w.id].day == TUESDAY


def test_a_weekly_volume_crossed_warns_and_saves() -> None:
    api = active()
    sunday = MONDAY + timedelta(days=6)
    long_run = workout_on(api, sunday)
    next_monday = sunday + timedelta(days=1)
    day = by_day(options(api, long_run, next_monday))[next_monday.isoformat()]
    assert day["state"] == "possible" and day["judged"]["blocking"] == []
    assert any("Semaine du" in m for m in day["judged"]["warnings"])
    saved = api.http.post(
        f"/workouts/{long_run.id}/move", json={"day": next_monday.isoformat()}
    )
    assert saved.status_code == 200
    assert saved.json()["judged"]["warnings"]


def test_the_race_a_past_or_held_seance_is_not_offered() -> None:
    api = active()
    w = first_workout(api)
    memory = api.store.memory
    memory.workouts[w.id] = replace(memory.workouts[w.id], kind=SessionType.RACE)
    assert api.http.get(f"/workouts/{w.id}").json()["can_edit"] is False
    refused = api.http.get(f"/workouts/{w.id}/move-options")
    assert refused.json()["code"] == "WORKOUT_NOT_EDITABLE"
    memory.workouts[w.id] = replace(
        memory.workouts[w.id], kind=SessionType.EASY, status=WorkoutStatus.DONE
    )
    assert api.http.get(f"/workouts/{w.id}").json()["can_edit"] is False
    moved = api.http.post(
        f"/workouts/{w.id}/move",
        json={"day": (MONDAY + timedelta(days=2)).isoformat()},
    )
    assert moved.json()["code"] == "WORKOUT_NOT_EDITABLE"
