from __future__ import annotations

from fastapi import APIRouter

from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.ingestion.service import IngestionService

router = APIRouter(prefix="/ingest", tags=["ingestion"])


def _build_service() -> IngestionService:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)
    return IngestionService(settings=settings, db_manager=db_manager)


@router.post("/fred")
def ingest_fred() -> dict[str, str | int | None]:
    service = _build_service()
    result = service.ingest_fred()
    return {
        "source_name": result.source_name,
        "run_id": result.run_id,
        "status": result.status,
        "records_written": result.records_written,
        "error_message": result.error_message,
    }


@router.post("/sec")
def ingest_sec() -> dict[str, str | int | None]:
    service = _build_service()
    result = service.ingest_sec()
    return {
        "source_name": result.source_name,
        "run_id": result.run_id,
        "status": result.status,
        "records_written": result.records_written,
        "error_message": result.error_message,
    }


@router.post("/world-bank")
def ingest_world_bank() -> dict[str, str | int | None]:
    service = _build_service()
    result = service.ingest_world_bank()
    return {
        "source_name": result.source_name,
        "run_id": result.run_id,
        "status": result.status,
        "records_written": result.records_written,
        "error_message": result.error_message,
    }


@router.get("/status/{source_name}")
def source_status(source_name: str) -> dict[str, str | int | None]:
    service = _build_service()
    return service.get_source_status(source_name)
