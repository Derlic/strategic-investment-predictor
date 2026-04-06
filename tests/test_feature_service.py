from datetime import UTC, datetime, timedelta

from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.features.service import FeatureEngineeringService


def test_refresh_features_writes_macro_and_company_features() -> None:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)

    now = datetime.now(UTC)
    older = (now - timedelta(days=380)).date()
    recent = (now - timedelta(days=10)).date()

    with db_manager.connect() as conn:
        conn.execute("DELETE FROM raw_macro_series")
        conn.execute("DELETE FROM raw_company_filings")
        conn.execute("DELETE FROM feature_store")

        conn.executemany(
            """
            INSERT INTO raw_macro_series (source, series_id, observation_date, value, units, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                ("fred", "CPIAUCSL", older, 280.0, "index", now),
                ("fred", "CPIAUCSL", recent, 308.0, "index", now),
                ("fred", "FEDFUNDS", recent, 5.25, "pct", now),
                ("fred", "UNRATE", recent, 3.9, "pct", now),
                ("fred", "DGS10", recent, 4.1, "pct", now),
            ],
        )

        conn.executemany(
            """
            INSERT INTO raw_company_filings (
                filing_id, cik, ticker, company_name, filing_type, filed_at,
                accession_number, filing_url, filing_text, extracted_summary, fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    "f1",
                    "0000320193",
                    "AAPL",
                    "Apple Inc.",
                    "10-K",
                    recent,
                    "0000320193-24-000123",
                    "https://example.com/f1",
                    None,
                    None,
                    now,
                ),
                (
                    "f2",
                    "0000320193",
                    "AAPL",
                    "Apple Inc.",
                    "8-K",
                    recent,
                    "0000320193-24-000124",
                    "https://example.com/f2",
                    None,
                    None,
                    now,
                ),
            ],
        )

    service = FeatureEngineeringService(db_manager)
    result = service.refresh_features()

    assert result.status == "succeeded"
    assert result.records_written >= 8

    macro_items = service.get_latest_features(entity_type="macro", limit=20)
    names = {item["feature_name"] for item in macro_items}
    assert "inflation_yoy_pct" in names
    assert "yield_spread_10y_ff_pct" in names

    company_items = service.get_company_features("AAPL", limit=20)
    company_names = {item["feature_name"] for item in company_items}
    assert "filing_count_365d" in company_names
    assert "filing_8k_ratio" in company_names
