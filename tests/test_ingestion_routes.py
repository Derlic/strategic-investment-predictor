from fastapi.testclient import TestClient

from sip.api.main import app


client = TestClient(app)


def test_source_status_never_run_defaults() -> None:
    response = client.get("/ingest/status/fred")
    payload = response.json()

    assert response.status_code == 200
    assert payload["source_name"] == "fred"
    assert payload["status"] in {"never-run", "succeeded", "failed"}
    assert "stale_after_days" in payload
    assert "is_stale" in payload


def test_source_status_for_sec_uses_sec_ttl() -> None:
    response = client.get("/ingest/status/sec")
    payload = response.json()

    assert response.status_code == 200
    assert payload["source_name"] == "sec"
    assert payload["stale_after_days"] == 3


def test_source_status_for_world_bank_uses_world_bank_ttl() -> None:
    response = client.get("/ingest/status/worldbank")
    payload = response.json()

    assert response.status_code == 200
    assert payload["source_name"] == "worldbank"
    assert payload["stale_after_days"] == 14
