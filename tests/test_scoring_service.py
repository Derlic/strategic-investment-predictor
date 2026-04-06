from datetime import UTC, datetime, timedelta

from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.scoring.service import ScoringService


def test_refresh_rankings_writes_theme_and_company_rankings() -> None:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)

    now = datetime.now(UTC)
    with db_manager.connect() as conn:
        conn.execute("DELETE FROM feature_store")
        conn.execute("DELETE FROM rankings")
        conn.execute("DELETE FROM ranking_components")
        conn.execute("DELETE FROM industry_theme_map")

        conn.executemany(
            """
            INSERT INTO feature_store (
                feature_id, entity_type, entity_id, feature_name, feature_value, feature_ts, source, run_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("m1", "macro", "US", "inflation_yoy_pct", 2.8, now, "fred", "seed"),
                ("m2", "macro", "US", "policy_rate_pct", 4.5, now, "fred", "seed"),
                ("m3", "macro", "US", "unemployment_rate_pct", 4.0, now, "fred", "seed"),
                ("m4", "macro", "US", "yield_spread_10y_ff_pct", -0.5, now, "fred", "seed"),
                ("c1", "company", "AAPL", "filing_count_365d", 8.0, now, "sec", "seed"),
                ("c2", "company", "AAPL", "filing_8k_ratio", 0.4, now, "sec", "seed"),
                ("c3", "company", "AAPL", "filing_recency_days", 12.0, now, "sec", "seed"),
                ("c4", "company", "MSFT", "filing_count_365d", 6.0, now - timedelta(days=1), "sec", "seed"),
                ("c5", "company", "MSFT", "filing_8k_ratio", 0.2, now - timedelta(days=1), "sec", "seed"),
                ("c6", "company", "MSFT", "filing_recency_days", 20.0, now - timedelta(days=1), "sec", "seed"),
            ],
        )

    service = ScoringService(db_manager)
    result = service.refresh_rankings()

    assert result.status == "succeeded"
    assert result.records_written > 0

    latest = service.get_rankings(limit=200)
    assert any(item["entity_type"] == "theme" for item in latest)
    assert any(item["entity_type"] == "company" for item in latest)

    first_ranking_id = str(latest[0]["ranking_id"])
    components = service.get_ranking_components(first_ranking_id)
    assert len(components) > 0
