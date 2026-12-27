from fastapi.testclient import TestClient
from support.fake_athletes import NOW, FakeAthletes, fake_services

from running.api.app import create_app


def test_a_new_athlete_has_no_first_name_yet() -> None:
    client = TestClient(create_app(fake_services()))

    assert client.get("/me").json() == {"first_name": None, "onboarding": "welcome"}


def test_the_first_name_is_stored_then_read_back() -> None:
    athletes = FakeAthletes()
    client = TestClient(create_app(fake_services(athletes)))

    response = client.put("/me/first-name", json={"first_name": "  Badr "})

    assert response.status_code == 200
    assert response.json() == {"first_name": "Badr", "onboarding": "import"}
    assert client.get("/me").json() == {"first_name": "Badr", "onboarding": "import"}
    assert athletes.updated_at == NOW


def test_an_empty_first_name_is_a_problem_with_a_stable_code() -> None:
    client = TestClient(create_app(fake_services()))

    response = client.put("/me/first-name", json={"first_name": " "})

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "FIRST_NAME_EMPTY"
    assert client.get("/me").json() == {"first_name": None, "onboarding": "welcome"}


def test_a_malformed_body_is_a_problem_too() -> None:
    client = TestClient(create_app(fake_services()))

    response = client.put("/me/first-name", json={})

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
