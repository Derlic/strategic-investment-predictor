from fastapi.testclient import TestClient

from sip.api.main import app


client = TestClient(app)


def test_rankings_refresh_and_list_endpoints() -> None:
    refresh_response = client.post("/rankings/refresh")
    refresh_payload = refresh_response.json()

    assert refresh_response.status_code == 200
    assert refresh_payload["status"] in {"succeeded", "failed"}

    list_response = client.get("/rankings")
    list_payload = list_response.json()

    assert list_response.status_code == 200
    assert "count" in list_payload
    assert "items" in list_payload


def test_rankings_history_endpoint_payload_shape() -> None:
    response = client.get("/rankings/history", params={"entity_type": "theme", "entity_id": "theme-ai-infra"})
    payload = response.json()

    assert response.status_code == 200
    assert "count" in payload
    assert "items" in payload
