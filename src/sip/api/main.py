from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from sip.api.routes.features import router as features_router
from sip.api.routes.health import router as health_router
from sip.api.routes.ingestion import router as ingestion_router
from sip.core.logging_config import configure_logging
from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)
    logger.info("Application startup complete")
    yield


app = FastAPI(
    title="Strategic Investment Predictor API",
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(health_router)
app.include_router(ingestion_router)
app.include_router(features_router)
