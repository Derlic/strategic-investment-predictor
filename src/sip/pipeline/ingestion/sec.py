from __future__ import annotations

from datetime import UTC, date, datetime

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from sip.core.settings import Settings
from sip.pipeline.ingestion.models import SecFiling


class SecEdgarConnector:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._client = client or httpx.Client(timeout=30.0)

    def fetch_recent_filings(
        self,
        tickers: list[str],
        forms: set[str],
        per_ticker_limit: int,
    ) -> list[SecFiling]:
        if not self._settings.sec_user_agent:
            raise ValueError("SIP_SEC_USER_AGENT is required for SEC ingestion")

        ticker_map = self._build_ticker_map()
        filings: list[SecFiling] = []
        for ticker in tickers:
            metadata = ticker_map.get(ticker.upper())
            if metadata is None:
                continue
            cik = metadata["cik"]
            company_name = metadata["title"]
            payload = self._request_json(f"{self._settings.sec_submissions_base_url}/CIK{cik}.json")
            filings.extend(
                self._extract_filings(
                    payload=payload,
                    cik=cik,
                    ticker=ticker.upper(),
                    company_name=company_name,
                    forms=forms,
                    per_ticker_limit=per_ticker_limit,
                )
            )
        return filings

    def _build_ticker_map(self) -> dict[str, dict[str, str]]:
        payload = self._request_json(self._settings.sec_ticker_url)
        mapping: dict[str, dict[str, str]] = {}
        for item in payload.values():
            ticker = str(item["ticker"]).upper()
            cik = str(item["cik_str"]).zfill(10)
            mapping[ticker] = {"cik": cik, "title": str(item.get("title", ticker))}
        return mapping

    def _extract_filings(
        self,
        payload: dict,
        cik: str,
        ticker: str,
        company_name: str,
        forms: set[str],
        per_ticker_limit: int,
    ) -> list[SecFiling]:
        recent = payload.get("filings", {}).get("recent", {})
        form_items = recent.get("form", [])
        accession_items = recent.get("accessionNumber", [])
        date_items = recent.get("filingDate", [])
        primary_document_items = recent.get("primaryDocument", [])

        collected: list[SecFiling] = []
        fetched_at = datetime.now(UTC)
        for idx, form in enumerate(form_items):
            if forms and form not in forms:
                continue
            accession_number = accession_items[idx]
            accession_no_dash = accession_number.replace("-", "")
            filing_url = (
                f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
                f"{accession_no_dash}/{primary_document_items[idx]}"
            )
            collected.append(
                SecFiling(
                    filing_id=f"{cik}-{accession_no_dash}",
                    cik=cik,
                    ticker=ticker,
                    company_name=company_name,
                    filing_type=form,
                    filed_at=date.fromisoformat(date_items[idx]),
                    accession_number=accession_number,
                    filing_url=filing_url,
                    fetched_at=fetched_at,
                )
            )
            if len(collected) >= per_ticker_limit:
                break
        return collected

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def _request_json(self, url: str) -> dict:
        response = self._client.get(
            url,
            headers={
                "User-Agent": self._settings.sec_user_agent,
                "Accept": "application/json",
            },
        )
        response.raise_for_status()
        return response.json()

    def close(self) -> None:
        self._client.close()
