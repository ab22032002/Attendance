from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_database_health_check():
    response = client.get("/health/db")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["result"] == 1