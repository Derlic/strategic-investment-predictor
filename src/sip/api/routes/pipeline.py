from __future__ import annotations

from fastapi import APIRouter

from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.orchestration.service import PipelineOrchestrationService

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


def _build_service() -> PipelineOrchestrationService:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)
    return PipelineOrchestrationService(settings=settings, db_manager=db_manager)


@router.post("/run")
def run_pipeline() -> dict[str, object]:
    service = _build_service()
    return service.run_full_pipeline()


@router.get("/status")
def pipeline_status() -> dict[str, object]:
    service = _build_service()
    return service.pipeline_status()
