from __future__ import annotations

from datetime import UTC, date, datetime

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from sip.core.settings import Settings
from sip.pipeline.ingestion.models import MacroObservation


class FredConnector:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._client = client or httpx.Client(timeout=30.0)

    def fetch_observations(self, series_id: str) -> list[MacroObservation]:
        if not self._settings.fred_api_key:
            raise ValueError("SIP_FRED_API_KEY is required for FRED ingestion")

        payload = self._request_series(series_id)
        observations: list[MacroObservation] = []
        fetched_at = datetime.now(UTC)
        for entry in payload.get("observations", []):
            value_raw = entry.get("value")
            value = None if value_raw in {None, "."} else float(value_raw)
            observations.append(
                MacroObservation(
                    source="fred",
                    series_id=series_id,
                    observation_date=date.fromisoformat(entry["date"]),
                    value=value,
                    units=payload.get("units", "index"),
                    fetched_at=fetched_at,
                )
            )
        return observations

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def _request_series(self, series_id: str) -> dict:
        response = self._client.get(
            self._settings.fred_base_url,
            params={
                "api_key": self._settings.fred_api_key,
                "file_type": "json",
                "series_id": series_id,
            },
        )
        response.raise_for_status()
        return response.json()

    def close(self) -> None:
        self._client.close()
