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


def test_theme_component_rows_reflect_adjusted_values() -> None:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)

    now = datetime.now(UTC)
    with db_manager.connect() as conn:
        conn.execute("DELETE FROM feature_store")
        conn.execute("DELETE FROM rankings")
        conn.execute("DELETE FROM ranking_components")
        conn.execute("DELETE FROM industry_theme_map")
        conn.execute("DELETE FROM data_source_status")

        conn.executemany(
            """
            INSERT INTO feature_store (
                feature_id, entity_type, entity_id, feature_name, feature_value, feature_ts, source, run_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("m1", "macro", "US", "inflation_yoy_pct", 2.4, now, "fred", "seed"),
                ("m2", "macro", "US", "policy_rate_pct", 4.0, now, "fred", "seed"),
                ("m3", "macro", "US", "unemployment_rate_pct", 3.9, now, "fred", "seed"),
                ("m4", "macro", "US", "yield_spread_10y_ff_pct", 0.6, now, "fred", "seed"),
                ("m5", "macro", "US", "gdp_growth_pct", 2.7, now, "worldbank", "seed"),
                ("m6", "macro", "US", "wb_inflation_pct", 2.3, now, "worldbank", "seed"),
                ("m7", "macro", "US", "exports_share_gdp_pct", 14.0, now, "worldbank", "seed"),
                ("m8", "macro", "US", "imports_share_gdp_pct", 16.0, now, "worldbank", "seed"),
            ],
        )

        conn.executemany(
            """
            INSERT INTO data_source_status (
                source_name, last_success_at, last_attempt_at, status, error_message, stale_after_days
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                ("fred", now, now, "succeeded", None, 7),
                ("worldbank", now, now, "succeeded", None, 14),
            ],
        )

    service = ScoringService(db_manager)
    result = service.refresh_rankings()
    assert result.status == "succeeded"

    theme_rankings = service.get_rankings(entity_type="theme", horizon="medium", limit=200)
    ai_row = next(item for item in theme_rankings if "Infrastructure" in str(item["entity_id"]))
    ai_components = service.get_ranking_components(str(ai_row["ranking_id"]))

    tech_momentum = next(item for item in ai_components if item["component_name"] == "tech_momentum")
    assert float(tech_momentum["component_value"]) > 50.0


def test_theme_confidence_strict_penalty_for_missing_world_bank_features() -> None:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)

    now = datetime.now(UTC)
    with db_manager.connect() as conn:
        conn.execute("DELETE FROM feature_store")
        conn.execute("DELETE FROM rankings")
        conn.execute("DELETE FROM ranking_components")
        conn.execute("DELETE FROM industry_theme_map")
        conn.execute("DELETE FROM data_source_status")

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
            ],
        )

        conn.execute(
            """
            INSERT INTO data_source_status (
                source_name, last_success_at, last_attempt_at, status, error_message, stale_after_days
            ) VALUES ('fred', ?, ?, 'succeeded', NULL, 7)
            """,
            [now, now],
        )

    service = ScoringService(db_manager)
    result = service.refresh_rankings()
    assert result.status == "succeeded"

    theme_rankings = service.get_rankings(entity_type="theme", horizon="medium", limit=200)
    ai_row = next(item for item in theme_rankings if "Infrastructure" in str(item["entity_id"]))
    assert float(ai_row["confidence"]) < 20.0


def test_theme_scores_and_confidence_differ_by_exposure_signals() -> None:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)

    now = datetime.now(UTC)
    with db_manager.connect() as conn:
        conn.execute("DELETE FROM feature_store")
        conn.execute("DELETE FROM rankings")
        conn.execute("DELETE FROM ranking_components")
        conn.execute("DELETE FROM industry_theme_map")
        conn.execute("DELETE FROM company_theme_exposure")
        conn.execute("DELETE FROM data_source_status")

        conn.executemany(
            """
            INSERT INTO feature_store (
                feature_id, entity_type, entity_id, feature_name, feature_value, feature_ts, source, run_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("m1", "macro", "US", "inflation_yoy_pct", 2.3, now, "fred", "seed"),
                ("m2", "macro", "US", "policy_rate_pct", 4.0, now, "fred", "seed"),
                ("m3", "macro", "US", "unemployment_rate_pct", 3.9, now, "fred", "seed"),
                ("m4", "macro", "US", "yield_spread_10y_ff_pct", 0.4, now, "fred", "seed"),
                ("m5", "macro", "US", "gdp_growth_pct", 2.8, now, "worldbank", "seed"),
                ("m6", "macro", "US", "wb_inflation_pct", 2.1, now, "worldbank", "seed"),
                ("m7", "macro", "US", "exports_share_gdp_pct", 15.0, now, "worldbank", "seed"),
                ("m8", "macro", "US", "imports_share_gdp_pct", 14.5, now, "worldbank", "seed"),
            ],
        )

        conn.executemany(
            """
            INSERT INTO data_source_status (
                source_name, last_success_at, last_attempt_at, status, error_message, stale_after_days
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                ("fred", now, now, "succeeded", None, 7),
                ("worldbank", now, now, "succeeded", None, 14),
            ],
        )

        conn.executemany(
            """
            INSERT INTO industry_theme_map (
                theme_id, theme_name, description, source, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'active', ?, ?)
            """,
            [
                ("theme-ai-infra", "AI Infrastructure", "AI stack", "test", now, now),
                ("theme-utilities", "Utilities", "Power and grid", "test", now, now),
            ],
        )

        conn.executemany(
            """
            INSERT INTO company_theme_exposure (
                ticker, theme_id, exposure_score, confidence, evidence_count, source, computed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("NVDA", "theme-ai-infra", 95.0, 92.0, 6, "test", now),
                ("MSFT", "theme-ai-infra", 90.0, 88.0, 5, "test", now),
                ("DUK", "theme-utilities", 62.0, 55.0, 2, "test", now),
            ],
        )

    service = ScoringService(db_manager)
    result = service.refresh_rankings()
    assert result.status == "succeeded"

    ranked = service.get_rankings(entity_type="theme", horizon="medium", limit=50)
    ai_row = next(item for item in ranked if item["entity_id"] == "Ai Infrastructure")
    utilities_row = next(item for item in ranked if item["entity_id"] == "Utilities")

    assert float(ai_row["score"]) != float(utilities_row["score"])
    assert float(ai_row["confidence"]) != float(utilities_row["confidence"])
