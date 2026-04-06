from __future__ import annotations

from sip.db.connection import DuckDBManager


DDL_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS run_metadata (
        run_id VARCHAR PRIMARY KEY,
        run_started_at TIMESTAMP NOT NULL,
        run_finished_at TIMESTAMP,
        run_type VARCHAR NOT NULL,
        status VARCHAR NOT NULL,
        notes VARCHAR
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS data_source_status (
        source_name VARCHAR PRIMARY KEY,
        last_success_at TIMESTAMP,
        last_attempt_at TIMESTAMP,
        status VARCHAR NOT NULL,
        error_message VARCHAR,
        stale_after_days INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_macro_series (
        source VARCHAR NOT NULL,
        series_id VARCHAR NOT NULL,
        observation_date DATE NOT NULL,
        value DOUBLE,
        units VARCHAR,
        fetched_at TIMESTAMP NOT NULL,
        PRIMARY KEY (series_id, observation_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_news_events (
        event_id VARCHAR PRIMARY KEY,
        source VARCHAR NOT NULL,
        published_at TIMESTAMP NOT NULL,
        country_code VARCHAR,
        topic VARCHAR,
        tone DOUBLE,
        relevance DOUBLE,
        payload_json VARCHAR
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_company_filings (
        filing_id VARCHAR PRIMARY KEY,
        cik VARCHAR,
        ticker VARCHAR,
        company_name VARCHAR,
        filing_type VARCHAR,
        filed_at DATE,
        accession_number VARCHAR,
        filing_url VARCHAR,
        filing_text VARCHAR,
        extracted_summary VARCHAR,
        fetched_at TIMESTAMP NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_market_data (
        ticker VARCHAR NOT NULL,
        price_date DATE NOT NULL,
        open DOUBLE,
        high DOUBLE,
        low DOUBLE,
        close DOUBLE,
        volume BIGINT,
        fetched_at TIMESTAMP NOT NULL,
        PRIMARY KEY (ticker, price_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_github_signals (
        signal_id VARCHAR PRIMARY KEY,
        repository VARCHAR,
        topic VARCHAR,
        stars INTEGER,
        forks INTEGER,
        watchers INTEGER,
        signal_date DATE,
        fetched_at TIMESTAMP NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_research_signals (
        signal_id VARCHAR PRIMARY KEY,
        source VARCHAR,
        topic VARCHAR,
        paper_count INTEGER,
        citation_count BIGINT,
        signal_date DATE,
        fetched_at TIMESTAMP NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS industry_theme_map (
        theme_id VARCHAR PRIMARY KEY,
        theme_name VARCHAR NOT NULL,
        description VARCHAR,
        source VARCHAR NOT NULL,
        status VARCHAR NOT NULL,
        created_at TIMESTAMP NOT NULL,
        updated_at TIMESTAMP NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS company_theme_exposure (
        ticker VARCHAR NOT NULL,
        theme_id VARCHAR NOT NULL,
        exposure_score DOUBLE NOT NULL,
        confidence DOUBLE NOT NULL,
        evidence_count INTEGER NOT NULL,
        source VARCHAR NOT NULL,
        computed_at TIMESTAMP NOT NULL,
        PRIMARY KEY (ticker, theme_id, computed_at)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS feature_store (
        feature_id VARCHAR PRIMARY KEY,
        entity_type VARCHAR NOT NULL,
        entity_id VARCHAR NOT NULL,
        feature_name VARCHAR NOT NULL,
        feature_value DOUBLE,
        feature_ts TIMESTAMP NOT NULL,
        source VARCHAR NOT NULL,
        run_id VARCHAR
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rankings (
        ranking_id VARCHAR PRIMARY KEY,
        entity_type VARCHAR NOT NULL,
        entity_id VARCHAR NOT NULL,
        horizon VARCHAR NOT NULL,
        score DOUBLE NOT NULL,
        confidence DOUBLE NOT NULL,
        scored_at TIMESTAMP NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ranking_components (
        component_id VARCHAR PRIMARY KEY,
        ranking_id VARCHAR NOT NULL,
        component_name VARCHAR NOT NULL,
        component_value DOUBLE,
        component_weight DOUBLE,
        weighted_value DOUBLE,
        evidence_ref VARCHAR
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS explanation_cache (
        explanation_id VARCHAR PRIMARY KEY,
        entity_type VARCHAR NOT NULL,
        entity_id VARCHAR NOT NULL,
        horizon VARCHAR,
        explanation_type VARCHAR NOT NULL,
        model_name VARCHAR,
        prompt_hash VARCHAR,
        generated_text VARCHAR NOT NULL,
        grounded_evidence_json VARCHAR,
        generated_at TIMESTAMP NOT NULL
    )
    """,
]


def initialize_database(db_manager: DuckDBManager) -> None:
    with db_manager.connect() as conn:
        for statement in DDL_STATEMENTS:
            conn.execute(statement)
