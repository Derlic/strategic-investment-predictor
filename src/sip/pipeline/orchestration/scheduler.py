from __future__ import annotations

import logging
from importlib import import_module
from datetime import UTC, datetime

from sip.core.settings import Settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.orchestration.service import PipelineOrchestrationService

logger = logging.getLogger(__name__)


def create_scheduler(settings: Settings):
    blocking_module = import_module("apscheduler.schedulers.blocking")
    trigger_module = import_module("apscheduler.triggers.cron")
    scheduler = blocking_module.BlockingScheduler(timezone="UTC")

    def _run_job() -> None:
        db_manager = DuckDBManager(settings)
        initialize_database(db_manager)
        service = PipelineOrchestrationService(settings=settings, db_manager=db_manager)
        result = service.run_full_pipeline()
        logger.info("Scheduled pipeline run completed: %s", result.get("status"))

    scheduler.add_job(
        _run_job,
        trigger_module.CronTrigger.from_crontab(settings.scheduler_cron, timezone="UTC"),
        id="full_pipeline",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300,
    )
    return scheduler


def run_scheduler_forever(settings: Settings) -> None:
    scheduler = create_scheduler(settings)
    logger.info("Scheduler initialized with cron %s", settings.scheduler_cron)

    if settings.scheduler_run_on_start:
        logger.info("Running immediate startup pipeline execution")
        db_manager = DuckDBManager(settings)
        initialize_database(db_manager)
        service = PipelineOrchestrationService(settings=settings, db_manager=db_manager)
        service.run_full_pipeline()

    logger.info("Starting blocking scheduler at %s", datetime.now(UTC).isoformat())
    scheduler.start()
