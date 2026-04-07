from __future__ import annotations

from datetime import UTC, date, datetime

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from sip.core.settings import Settings
from sip.pipeline.ingestion.models import MacroObservation


class WorldBankConnector:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._client = client or httpx.Client(timeout=30.0)

    def fetch_observations(self, country_code: str, indicator_code: str) -> list[MacroObservation]:
        payload = self._request_indicator(country_code=country_code, indicator_code=indicator_code)
        items = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
        fetched_at = datetime.now(UTC)
        series_id = f"WB:{country_code.upper()}:{indicator_code.upper()}"

        observations: list[MacroObservation] = []
        for item in items:
            year = item.get("date")
            if not year:
                continue
            value = item.get("value")
            observations.append(
                MacroObservation(
                    source="worldbank",
                    series_id=series_id,
                    observation_date=date(int(str(year)), 1, 1),
                    value=float(value) if value is not None else None,
                    units=item.get("unit") or "world-bank-indicator",
                    fetched_at=fetched_at,
                )
            )
        return observations

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def _request_indicator(self, country_code: str, indicator_code: str) -> list[object]:
        url = (
            f"{self._settings.world_bank_base_url.rstrip('/')}/"
            f"{country_code}/indicator/{indicator_code}"
        )
        response = self._client.get(
            url,
            params={
                "format": "json",
                "per_page": self._settings.world_bank_per_series_limit,
            },
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            raise ValueError("Unexpected World Bank API payload format")
        return payload

    def close(self) -> None:
        self._client.close()
