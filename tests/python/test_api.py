from fastapi.testclient import TestClient

from dategate.api import app


def test_health_reports_ready() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
