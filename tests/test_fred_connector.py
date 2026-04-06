from datetime import date

import httpx

from sip.core.settings import Settings
from sip.pipeline.ingestion.fred import FredConnector


def test_fred_connector_parses_observations() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            json={
                "units": "Index 1982-1984=100",
                "observations": [
                    {"date": "2025-01-01", "value": "315.2"},
                    {"date": "2025-02-01", "value": "."},
                ],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings(SIP_FRED_API_KEY="demo")
    connector = FredConnector(settings=settings, client=client)

    observations = connector.fetch_observations("CPIAUCSL")

    assert len(observations) == 2
    assert observations[0].series_id == "CPIAUCSL"
    assert observations[0].observation_date == date(2025, 1, 1)
    assert observations[0].value == 315.2
    assert observations[1].value is None
