from __future__ import annotations

from fastapi import APIRouter, Query

from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.features.service import FeatureEngineeringService

router = APIRouter(prefix="/features", tags=["features"])


def _build_service() -> FeatureEngineeringService:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)
    return FeatureEngineeringService(db_manager=db_manager)


@router.post("/refresh")
def refresh_features() -> dict[str, str | int | None]:
    service = _build_service()
    result = service.refresh_features()
    return {
        "run_id": result.run_id,
        "status": result.status,
        "records_written": result.records_written,
        "error_message": result.error_message,
    }


@router.get("/latest")
def latest_features(
    entity_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, object]:
    service = _build_service()
    items = service.get_latest_features(entity_type=entity_type, limit=limit)
    return {"count": len(items), "items": items}


@router.get("/company/{ticker}")
def company_features(
    ticker: str,
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    service = _build_service()
    items = service.get_company_features(ticker=ticker, limit=limit)
    return {"count": len(items), "items": items}
