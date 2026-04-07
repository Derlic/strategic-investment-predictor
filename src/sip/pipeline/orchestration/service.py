from __future__ import annotations

from datetime import UTC, datetime

from sip.core.settings import Settings
from sip.db.connection import DuckDBManager
from sip.pipeline.features.service import FeatureEngineeringService
from sip.pipeline.ingestion.service import IngestionService
from sip.pipeline.orchestration.overrides import OverrideService
from sip.pipeline.scoring.service import ScoringService


class PipelineOrchestrationService:
    def __init__(self, settings: Settings, db_manager: DuckDBManager) -> None:
        self._settings = settings
        self._db_manager = db_manager

    def run_full_pipeline(self) -> dict[str, object]:
        started_at = datetime.now(UTC)
        ingestion = IngestionService(self._settings, self._db_manager)
        overrides = OverrideService(self._settings, self._db_manager)
        features = FeatureEngineeringService(self._db_manager)
        scoring = ScoringService(self._db_manager)

        steps: list[dict[str, object]] = []

        fred_result = ingestion.ingest_fred()
        steps.append(
            {
                "step": "ingest_fred",
                "status": fred_result.status,
                "records_written": fred_result.records_written,
                "run_id": fred_result.run_id,
                "error_message": fred_result.error_message,
            }
        )

        sec_result = ingestion.ingest_sec()
        steps.append(
            {
                "step": "ingest_sec",
                "status": sec_result.status,
                "records_written": sec_result.records_written,
                "run_id": sec_result.run_id,
                "error_message": sec_result.error_message,
            }
        )

        world_bank_result = ingestion.ingest_world_bank()
        steps.append(
            {
                "step": "ingest_world_bank",
                "status": world_bank_result.status,
                "records_written": world_bank_result.records_written,
                "run_id": world_bank_result.run_id,
                "error_message": world_bank_result.error_message,
            }
        )

        feature_result = features.refresh_features()
        steps.append(
            {
                "step": "refresh_features",
                "status": feature_result.status,
                "records_written": feature_result.records_written,
                "run_id": feature_result.run_id,
                "error_message": feature_result.error_message,
            }
        )

        override_result = overrides.apply_overrides()
        steps.append(
            {
                "step": "apply_overrides",
                "status": "succeeded",
                "records_written": int(override_result["theme_rows_written"]) + int(
                    override_result["company_exposure_rows_written"]
                ),
                "run_id": None,
                "error_message": None,
            }
        )

        scoring_result = scoring.refresh_rankings()
        steps.append(
            {
                "step": "refresh_rankings",
                "status": scoring_result.status,
                "records_written": scoring_result.records_written,
                "run_id": scoring_result.run_id,
                "error_message": scoring_result.error_message,
            }
        )

        statuses = [str(item["status"]) for item in steps]
        if all(status == "succeeded" for status in statuses):
            overall_status = "succeeded"
        elif any(status == "succeeded" for status in statuses):
            overall_status = "partial"
        else:
            overall_status = "failed"

        ended_at = datetime.now(UTC)
        return {
            "status": overall_status,
            "started_at": started_at.isoformat(),
            "ended_at": ended_at.isoformat(),
            "steps": steps,
        }

    def pipeline_status(self) -> dict[str, object]:
        ingestion = IngestionService(self._settings, self._db_manager)
        sources = ingestion.get_all_source_statuses()

        with self._db_manager.connect() as conn:
            run_rows = conn.execute(
                """
                SELECT run_type, status, run_started_at, run_finished_at, notes
                FROM run_metadata
                ORDER BY run_started_at DESC
                LIMIT 25
                """
            ).fetchall()

        degraded = [item for item in sources if bool(item.get("is_stale"))]
        return {
            "scheduler_enabled": self._settings.scheduler_enabled,
            "scheduler_cron": self._settings.scheduler_cron,
            "sources": sources,
            "degraded_sources": degraded,
            "recent_runs": [
                {
                    "run_type": row[0],
                    "status": row[1],
                    "run_started_at": str(row[2]) if row[2] else None,
                    "run_finished_at": str(row[3]) if row[3] else None,
                    "notes": row[4],
                }
                for row in run_rows
            ],
        }
