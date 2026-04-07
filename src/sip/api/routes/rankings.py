from __future__ import annotations

from fastapi import APIRouter, Query

from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.scoring.service import ScoringService
from sip.core.settings import get_settings

router = APIRouter(prefix="/rankings", tags=["rankings"])


def _build_service() -> ScoringService:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)
    return ScoringService(db_manager=db_manager)


@router.post("/refresh")
def refresh_rankings() -> dict[str, str | int | None]:
    service = _build_service()
    result = service.refresh_rankings()
    return {
        "run_id": result.run_id,
        "status": result.status,
        "records_written": result.records_written,
        "error_message": result.error_message,
    }


@router.get("")
def list_rankings(
    entity_type: str | None = Query(default=None),
    horizon: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, object]:
    service = _build_service()
    items = service.get_rankings(entity_type=entity_type, horizon=horizon, limit=limit)
    response_items = [
        {
            "entity_id": item["entity_id"],
            "score": item["score"],
            "confidence": item["confidence"],
            "scored_at": item["scored_at"],
        }
        for item in items
    ]
    return {"count": len(response_items), "items": response_items}


@router.get("/history")
def ranking_history(
    entity_type: str = Query(...),
    entity_id: str = Query(...),
    limit: int = Query(default=50, ge=1, le=500),
) -> dict[str, object]:
    service = _build_service()
    items = service.get_ranking_history(entity_type=entity_type, entity_id=entity_id, limit=limit)
    response_items = [
        {
            "entity_id": item["entity_id"],
            "score": item["score"],
            "confidence": item["confidence"],
            "scored_at": item["scored_at"],
        }
        for item in items
    ]
    return {"count": len(response_items), "items": response_items}


@router.get("/components/{ranking_id}")
def ranking_components(ranking_id: str) -> dict[str, object]:
    service = _build_service()
    items = service.get_ranking_components(ranking_id=ranking_id)
    return {"count": len(items), "items": items}
