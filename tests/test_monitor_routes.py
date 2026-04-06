from fastapi.testclient import TestClient

from sip.api.main import app


client = TestClient(app)


def test_macro_monitor_route_payload_shape() -> None:
    response = client.get("/monitor/macro/latest")
    payload = response.json()

    assert response.status_code == 200
    assert "count" in payload
    assert "items" in payload


def test_geopolitical_monitor_route_payload_shape() -> None:
    response = client.get("/monitor/geopolitical/summary", params={"days": 30})
    payload = response.json()

    assert response.status_code == 200
    assert "count" in payload
    assert "items" in payload


def test_technology_monitor_route_payload_shape() -> None:
    response = client.get("/monitor/technology/summary", params={"days": 90})
    payload = response.json()

    assert response.status_code == 200
    assert "github" in payload
    assert "research" in payload


def test_backtest_monitor_route_payload_shape() -> None:
    response = client.get("/monitor/backtest/history")
    payload = response.json()

    assert response.status_code == 200
    assert "count" in payload
    assert "items" in payload
