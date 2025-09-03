from fastapi.testclient import TestClient
from backend.app import app

client = TestClient(app)


def test_healthz():
    response = client.get("/healthcheck")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}