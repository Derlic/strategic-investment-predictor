from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database


EXPECTED_TABLES = {
    "run_metadata",
    "data_source_status",
    "raw_macro_series",
    "raw_news_events",
    "raw_company_filings",
    "raw_market_data",
    "raw_github_signals",
    "raw_research_signals",
    "industry_theme_map",
    "company_theme_exposure",
    "feature_store",
    "rankings",
    "ranking_components",
    "explanation_cache",
}


def test_initialize_database_creates_expected_tables() -> None:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)

    with db_manager.connect() as conn:
        rows = conn.execute("SHOW TABLES").fetchall()

    names = {row[0] for row in rows}
    assert EXPECTED_TABLES.issubset(names)
