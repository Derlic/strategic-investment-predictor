from datetime import UTC, datetime

from sip.core.settings import Settings, get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.explanations.service import ExplanationService


def test_explanation_service_uses_grounded_template_without_ollama() -> None:
    baseline = get_settings()
    db_manager = DuckDBManager(baseline)
    initialize_database(db_manager)

    with db_manager.connect() as conn:
        conn.execute("DELETE FROM rankings")
        conn.execute("DELETE FROM ranking_components")
        conn.execute("DELETE FROM explanation_cache")
        conn.execute("DELETE FROM industry_theme_map")

        conn.execute(
            """
            INSERT INTO industry_theme_map (
                theme_id, theme_name, description, source, status, created_at, updated_at
            ) VALUES ('theme-ai-infra', 'AI Infrastructure', 'Semis cloud and model infra', 'test', 'active', ?, ?)
            """,
            [datetime.now(UTC), datetime.now(UTC)],
        )

        conn.execute(
            """
            INSERT INTO rankings (
                ranking_id, entity_type, entity_id, horizon, score, confidence, scored_at
            ) VALUES ('rank-1', 'theme', 'AI Infrastructure', 'medium', 72.5, 81.0, ?)
            """,
            [datetime.now(UTC)],
        )
        conn.executemany(
            """
            INSERT INTO ranking_components (
                component_id, ranking_id, component_name, component_value,
                component_weight, weighted_value, evidence_ref
            ) VALUES (?, 'rank-1', ?, ?, ?, ?, ?)
            """,
            [
                ("c1", "macro_tailwind", 70.0, 0.2, 14.0, "feature_store:macro_tailwind"),
                ("c2", "tech_momentum", 80.0, 0.2, 16.0, "feature_store:tech_momentum"),
                ("c3", "persistence", 65.0, 0.15, 9.75, "feature_store:persistence"),
            ],
        )

    settings = Settings(SIP_OLLAMA_ENABLED=False)
    service = ExplanationService(settings=settings, db_manager=db_manager)
    result = service.explain_theme("theme-ai-infra", horizon="medium", use_cache=False)
    service.close()

    assert result.entity_type == "theme"
    assert result.entity_id == "AI Infrastructure"
    assert result.model_name == "grounded-template"
    assert "Bull case" in result.text


def test_explanation_service_returns_not_found_message_when_ranking_missing() -> None:
    baseline = get_settings()
    db_manager = DuckDBManager(baseline)
    initialize_database(db_manager)

    settings = Settings(SIP_OLLAMA_ENABLED=False)
    service = ExplanationService(settings=settings, db_manager=db_manager)
    result = service.explain_company("ZZZZ", horizon="medium", use_cache=False)
    service.close()

    assert result.entity_type == "company"
    assert "Run /rankings/refresh first" in result.text
