from fastapi.testclient import TestClient

from sip.api.main import app


client = TestClient(app)


def test_explain_theme_route_payload_shape() -> None:
    response = client.get("/explain/theme/theme-ai-infra", params={"horizon": "medium"})
    payload = response.json()

    assert response.status_code == 200
    assert payload["entity_type"] == "theme"
    assert "text" in payload
    assert "model_name" in payload


def test_explain_company_route_payload_shape() -> None:
    response = client.get("/explain/company/AAPL", params={"horizon": "medium"})
    payload = response.json()

    assert response.status_code == 200
    assert payload["entity_type"] == "company"
    assert "text" in payload
    assert "cached" in payload
