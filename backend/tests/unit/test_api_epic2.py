"""The epic 2 routes, on in-memory ports."""

from datetime import date

from fastapi.testclient import TestClient
from support.fake_athletes import FakeAthletes, fake_services
from support.fakes import FakeFacts, FakeJobs, FakeSource, FakeStore, run

from running.api.app import create_app
from running.application.ports.facts import BestEffort
from running.application.ports.source import SourceFailure

PROFILE = {
    "injuries_current": "",
    "injuries_past": " Périostite ",
    "available_days": ["sun", "tue"],
    "long_run_day": "sun",
    "unavailabilities": [{"start_on": "2027-01-10", "end_on": "2027-01-17"}],
    "timezone": "Europe/Paris",
}


def client(**parts) -> tuple[TestClient, dict]:
    athletes = FakeAthletes()
    parts = {
        "store": FakeStore(),
        "jobs": FakeJobs(),
        "source": FakeSource([run("i1", "2026-12-20")], date(2026, 12, 20)),
        "facts": FakeFacts(),
    } | parts
    test_client = TestClient(create_app(fake_services(athletes, **parts)))
    test_client.put("/me/first-name", json={"first_name": "Badr"})
    return test_client, parts


def test_the_import_starts_once_and_reports_its_batches() -> None:
    api, parts = client()

    assert api.get("/history-import").json()["status"] == "not_started"
    started = api.post("/history-import")

    assert started.status_code == 202
    assert started.json() | {"active_job_id": None} == {
        "status": "running",
        "batches_done": 0,
        "batches_total": 1,
        "ready": False,
        "error_code": None,
        "active_job_id": None,
    }
    assert parts["jobs"].batches == [0]


def test_a_refused_key_is_a_problem_with_its_code() -> None:
    source = FakeSource()
    source.failure = SourceFailure.KEY_REFUSED
    api, _ = client(source=source)

    response = api.post("/history-import")

    assert response.status_code == 502
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "INTERVALS_KEY_REFUSED"


def test_sync_is_idempotent_and_its_job_can_be_followed() -> None:
    api, parts = client()

    first = api.post("/sync").json()["job_id"]
    second = api.post("/sync").json()["job_id"]

    assert first == second and parts["jobs"].syncs == 1
    assert api.get(f"/jobs/{first}").json()["step"] == "transformation"
    missing = api.get("/jobs/9999")
    assert (missing.status_code, missing.json()["code"]) == (404, "JOB_NOT_FOUND")
    assert api.get("/sync-status").json() == {
        "reception_ok": None,
        "reception_code": None,
        "last_sync_at": None,
        "last_run": None,
        "active_job_id": first,
        "backup": {"state": "none", "last_success_at": None, "cause": None},
    }


def test_validating_the_profile_ends_onboarding() -> None:
    facts = FakeFacts()
    facts.efforts = [
        BestEffort("i1", date(2026, 12, 7), 3000, 690, "gap"),
        BestEffort("i1", date(2026, 11, 12), 5000, 1200, "gap"),
    ]
    api, _ = client(facts=facts)

    before = api.get("/runner-profile").json()
    assert before["validated"] is False
    assert before["threshold_proposal"]["s_per_km"] == 255
    refused = api.put("/runner-profile", json=PROFILE | {"threshold_s_per_km": None})
    assert refused.json()["code"] == "THRESHOLD_REQUIRED"

    done = api.put("/runner-profile", json=PROFILE | {"threshold_s_per_km": 255})

    assert done.status_code == 200
    body = done.json()
    assert body["profile"]["available_days"] == ["tue", "sun"]
    assert body["profile"]["injuries_past"] == "Périostite"
    assert body["threshold_in_force"] == {
        "s_per_km": 255,
        "effective_from": "2026-12-27",
    }
    assert body["threshold_proposal"] is None
    assert api.get("/me").json()["onboarding"] == "done"
    again = api.put("/runner-profile", json=PROFILE | {"threshold_s_per_km": 255})
    assert (again.status_code, again.json()["code"]) == (
        409,
        "PROFILE_ALREADY_VALIDATED",
    )


def test_a_profile_without_its_long_run_day_is_refused() -> None:
    api, _ = client()

    response = api.put(
        "/runner-profile",
        json=PROFILE | {"long_run_day": "mon", "threshold_s_per_km": 255},
    )

    assert (response.status_code, response.json()["code"]) == (
        422,
        "LONG_RUN_DAY_UNAVAILABLE",
    )


def test_details_change_and_the_threshold_is_corrected() -> None:
    api, _ = client()
    assert (
        api.post("/pace-threshold/corrections", json={"s_per_km": 250}).json()["code"]
        == "PROFILE_NOT_VALIDATED"
    )
    api.put("/runner-profile", json=PROFILE | {"threshold_s_per_km": 260})

    details = api.put(
        "/runner-profile/details", json=PROFILE | {"injuries_current": "Mollet"}
    )
    corrected = api.post("/pace-threshold/corrections", json={"s_per_km": 700})

    assert details.json()["profile"]["injuries_current"] == "Mollet"
    assert (corrected.status_code, corrected.json()["code"]) == (
        422,
        "THRESHOLD_OUT_OF_RANGE",
    )
    view = api.get("/pace-threshold").json()
    assert view["in_force"]["s_per_km"] == 260
    assert view["history"][0]["reason"] == "Corrigé par toi"
