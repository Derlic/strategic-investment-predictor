from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class MacroObservation:
    source: str
    series_id: str
    observation_date: date
    value: float | None
    units: str
    fetched_at: datetime


@dataclass(frozen=True)
class SecFiling:
    filing_id: str
    cik: str
    ticker: str
    company_name: str
    filing_type: str
    filed_at: date
    accession_number: str
    filing_url: str
    fetched_at: datetime


@dataclass(frozen=True)
class IngestionResult:
    source_name: str
    run_id: str
    status: str
    records_written: int
    error_message: str | None = None
