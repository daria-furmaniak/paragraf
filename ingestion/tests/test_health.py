from fastapi.testclient import TestClient

from ingestion.api import app

client = TestClient(app)


def test_health_returns_ok_with_pgvector_version() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["db"] == "ok"
    assert isinstance(body["pgvector"], str)
