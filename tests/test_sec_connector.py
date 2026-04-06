import httpx

from sip.core.settings import Settings
from sip.pipeline.ingestion.sec import SecEdgarConnector


def test_sec_connector_parses_recent_filings() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/company_tickers.json"):
            return httpx.Response(
                status_code=200,
                json={
                    "0": {"ticker": "AAPL", "cik_str": 320193, "title": "Apple Inc."},
                },
            )
        if url.endswith("/CIK0000320193.json"):
            return httpx.Response(
                status_code=200,
                json={
                    "filings": {
                        "recent": {
                            "form": ["10-K", "8-K"],
                            "accessionNumber": [
                                "0000320193-24-000123",
                                "0000320193-24-000124",
                            ],
                            "filingDate": ["2024-11-01", "2024-12-01"],
                            "primaryDocument": ["a10k.htm", "a8k.htm"],
                        }
                    }
                },
            )
        return httpx.Response(status_code=404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings(
        SIP_SEC_USER_AGENT="StrategicInvestmentPredictor/0.1 (tests@example.com)",
        SIP_SEC_TICKER_URL="https://example.com/company_tickers.json",
        SIP_SEC_SUBMISSIONS_BASE_URL="https://example.com",
    )
    connector = SecEdgarConnector(settings=settings, client=client)

    filings = connector.fetch_recent_filings(
        tickers=["AAPL"],
        forms={"10-K"},
        per_ticker_limit=5,
    )

    assert len(filings) == 1
    filing = filings[0]
    assert filing.ticker == "AAPL"
    assert filing.company_name == "Apple Inc."
    assert filing.filing_type == "10-K"
    assert "000032019324000123" in filing.filing_url
