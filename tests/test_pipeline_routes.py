from fastapi.testclient import TestClient

from sip.api.main import app


client = TestClient(app)


def test_pipeline_status_route_payload_shape() -> None:
    response = client.get("/pipeline/status")
    payload = response.json()

    assert response.status_code == 200
    assert "scheduler_enabled" in payload
    assert "sources" in payload
    assert "recent_runs" in payload


def test_pipeline_run_route_payload_shape() -> None:
    response = client.post("/pipeline/run")
    payload = response.json()

    assert response.status_code == 200
    assert payload["status"] in {"succeeded", "partial", "failed"}
    assert "steps" in payload
