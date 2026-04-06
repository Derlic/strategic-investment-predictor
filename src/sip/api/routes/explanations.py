from __future__ import annotations

from fastapi import APIRouter, Query

from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.explanations.service import ExplanationService

router = APIRouter(prefix="/explain", tags=["explanations"])


def _build_service() -> ExplanationService:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)
    return ExplanationService(settings=settings, db_manager=db_manager)


@router.get("/theme/{theme_id}")
def explain_theme(
    theme_id: str,
    horizon: str = Query(default="medium"),
    explanation_type: str = Query(default="summary"),
    use_cache: bool = Query(default=True),
) -> dict[str, object]:
    service = _build_service()
    result = service.explain_theme(
        theme_id=theme_id,
        horizon=horizon,
        explanation_type=explanation_type,
        use_cache=use_cache,
    )
    service.close()
    return {
        "entity_type": result.entity_type,
        "entity_id": result.entity_id,
        "horizon": result.horizon,
        "explanation_type": result.explanation_type,
        "text": result.text,
        "model_name": result.model_name,
        "cached": result.cached,
        "generated_at": result.generated_at,
    }


@router.get("/company/{ticker}")
def explain_company(
    ticker: str,
    horizon: str = Query(default="medium"),
    explanation_type: str = Query(default="summary"),
    use_cache: bool = Query(default=True),
) -> dict[str, object]:
    service = _build_service()
    result = service.explain_company(
        ticker=ticker,
        horizon=horizon,
        explanation_type=explanation_type,
        use_cache=use_cache,
    )
    service.close()
    return {
        "entity_type": result.entity_type,
        "entity_id": result.entity_id,
        "horizon": result.horizon,
        "explanation_type": result.explanation_type,
        "text": result.text,
        "model_name": result.model_name,
        "cached": result.cached,
        "generated_at": result.generated_at,
    }
