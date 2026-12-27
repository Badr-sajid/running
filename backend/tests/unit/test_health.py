from fastapi.testclient import TestClient
from support.fake_athletes import fake_services

from running.api.app import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app(fake_services()))

    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
