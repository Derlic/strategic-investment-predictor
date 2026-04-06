from fastapi.testclient import TestClient

from sip.api.main import app


client = TestClient(app)


def test_features_latest_endpoint_returns_payload_shape() -> None:
    response = client.get("/features/latest")
    payload = response.json()

    assert response.status_code == 200
    assert "count" in payload
    assert "items" in payload


def test_company_features_endpoint_returns_payload_shape() -> None:
    response = client.get("/features/company/AAPL")
    payload = response.json()

    assert response.status_code == 200
    assert "count" in payload
    assert "items" in payload
