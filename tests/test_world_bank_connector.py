from datetime import date

import httpx

from sip.core.settings import Settings
from sip.pipeline.ingestion.world_bank import WorldBankConnector


def test_world_bank_connector_parses_observations() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            json=[
                {"page": 1, "pages": 1, "per_page": "50", "total": 2},
                [
                    {"date": "2024", "value": 2.8, "unit": "%"},
                    {"date": "2023", "value": None, "unit": "%"},
                ],
            ],
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings()
    connector = WorldBankConnector(settings=settings, client=client)

    observations = connector.fetch_observations(country_code="USA", indicator_code="NY.GDP.MKTP.KD.ZG")

    assert len(observations) == 2
    assert observations[0].series_id == "WB:USA:NY.GDP.MKTP.KD.ZG"
    assert observations[0].observation_date == date(2024, 1, 1)
    assert observations[0].value == 2.8
    assert observations[1].value is None
