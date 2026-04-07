from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sip.core.settings import Settings
from sip.db.connection import DuckDBManager
from sip.pipeline.ingestion.fred import FredConnector
from sip.pipeline.ingestion.models import IngestionResult, MacroObservation, SecFiling
from sip.pipeline.ingestion.sec import SecEdgarConnector
from sip.pipeline.ingestion.world_bank import WorldBankConnector


class IngestionService:
    def __init__(self, settings: Settings, db_manager: DuckDBManager) -> None:
        self._settings = settings
        self._db_manager = db_manager

    def ingest_fred(self) -> IngestionResult:
        run_id = str(uuid4())
        started_at = datetime.now(UTC)
        series_ids = [item.strip() for item in self._settings.fred_series_ids.split(",") if item.strip()]
        connector = FredConnector(self._settings)

        with self._db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO run_metadata (run_id, run_started_at, run_type, status, notes)
                VALUES (?, ?, 'ingest_fred', 'running', ?)
                """,
                [run_id, started_at, f"series_count={len(series_ids)}"],
            )

            try:
                records_written = 0
                for series_id in series_ids:
                    observations = connector.fetch_observations(series_id)
                    records_written += self._upsert_macro_observations(conn, observations)

                finished_at = datetime.now(UTC)
                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'succeeded'
                    WHERE run_id = ?
                    """,
                    [finished_at, run_id],
                )
                self._upsert_source_status(conn, "fred", "succeeded", None)
                return IngestionResult(
                    source_name="fred",
                    run_id=run_id,
                    status="succeeded",
                    records_written=records_written,
                )
            except Exception as exc:
                finished_at = datetime.now(UTC)
                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'failed', notes = ?
                    WHERE run_id = ?
                    """,
                    [finished_at, str(exc), run_id],
                )
                self._upsert_source_status(conn, "fred", "failed", str(exc))
                return IngestionResult(
                    source_name="fred",
                    run_id=run_id,
                    status="failed",
                    records_written=0,
                    error_message=str(exc),
                )
            finally:
                connector.close()

    def ingest_sec(self) -> IngestionResult:
        run_id = str(uuid4())
        started_at = datetime.now(UTC)
        tickers = [item.strip().upper() for item in self._settings.sec_tickers.split(",") if item.strip()]
        forms = {item.strip().upper() for item in self._settings.sec_forms.split(",") if item.strip()}
        connector = SecEdgarConnector(self._settings)

        with self._db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO run_metadata (run_id, run_started_at, run_type, status, notes)
                VALUES (?, ?, 'ingest_sec', 'running', ?)
                """,
                [run_id, started_at, f"ticker_count={len(tickers)}"],
            )

            try:
                filings = connector.fetch_recent_filings(
                    tickers=tickers,
                    forms=forms,
                    per_ticker_limit=self._settings.sec_per_ticker_limit,
                )
                records_written = self._upsert_sec_filings(conn, filings)
                finished_at = datetime.now(UTC)
                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'succeeded'
                    WHERE run_id = ?
                    """,
                    [finished_at, run_id],
                )
                self._upsert_source_status(conn, "sec", "succeeded", None)
                return IngestionResult(
                    source_name="sec",
                    run_id=run_id,
                    status="succeeded",
                    records_written=records_written,
                )
            except Exception as exc:
                finished_at = datetime.now(UTC)
                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'failed', notes = ?
                    WHERE run_id = ?
                    """,
                    [finished_at, str(exc), run_id],
                )
                self._upsert_source_status(conn, "sec", "failed", str(exc))
                return IngestionResult(
                    source_name="sec",
                    run_id=run_id,
                    status="failed",
                    records_written=0,
                    error_message=str(exc),
                )
            finally:
                connector.close()

    def ingest_world_bank(self) -> IngestionResult:
        run_id = str(uuid4())
        started_at = datetime.now(UTC)
        countries = [item.strip().upper() for item in self._settings.world_bank_countries.split(",") if item.strip()]
        indicators = [
            item.strip().upper()
            for item in self._settings.world_bank_indicators.split(",")
            if item.strip()
        ]
        connector = WorldBankConnector(self._settings)

        with self._db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO run_metadata (run_id, run_started_at, run_type, status, notes)
                VALUES (?, ?, 'ingest_world_bank', 'running', ?)
                """,
                [run_id, started_at, f"country_count={len(countries)};indicator_count={len(indicators)}"],
            )

            try:
                records_written = 0
                for country in countries:
                    for indicator in indicators:
                        observations = connector.fetch_observations(country_code=country, indicator_code=indicator)
                        records_written += self._upsert_macro_observations(conn, observations)

                finished_at = datetime.now(UTC)
                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'succeeded'
                    WHERE run_id = ?
                    """,
                    [finished_at, run_id],
                )
                self._upsert_source_status(conn, "worldbank", "succeeded", None)
                return IngestionResult(
                    source_name="worldbank",
                    run_id=run_id,
                    status="succeeded",
                    records_written=records_written,
                )
            except Exception as exc:
                finished_at = datetime.now(UTC)
                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'failed', notes = ?
                    WHERE run_id = ?
                    """,
                    [finished_at, str(exc), run_id],
                )
                self._upsert_source_status(conn, "worldbank", "failed", str(exc))
                return IngestionResult(
                    source_name="worldbank",
                    run_id=run_id,
                    status="failed",
                    records_written=0,
                    error_message=str(exc),
                )
            finally:
                connector.close()

    def _upsert_macro_observations(
        self,
        conn,
        observations: list[MacroObservation],
    ) -> int:
        if not observations:
            return 0

        conn.executemany(
            """
            INSERT OR REPLACE INTO raw_macro_series (
                source,
                series_id,
                observation_date,
                value,
                units,
                fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    item.source,
                    item.series_id,
                    item.observation_date,
                    item.value,
                    item.units,
                    item.fetched_at,
                )
                for item in observations
            ],
        )
        return len(observations)

    def _upsert_source_status(self, conn, source_name: str, status: str, error_message: str | None) -> None:
        ttl_days = self._source_ttl_days(source_name)
        attempted_at = datetime.now(UTC)
        previous = conn.execute(
            """
            SELECT last_success_at
            FROM data_source_status
            WHERE source_name = ?
            """,
            [source_name],
        ).fetchone()
        previous_success_at = previous[0] if previous else None
        successful_at = attempted_at if status == "succeeded" else previous_success_at

        conn.execute(
            """
            INSERT OR REPLACE INTO data_source_status (
                source_name,
                last_success_at,
                last_attempt_at,
                status,
                error_message,
                stale_after_days
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [source_name, successful_at, attempted_at, status, error_message, ttl_days],
        )

    def get_source_status(self, source_name: str) -> dict[str, str | int | bool | None]:
        with self._db_manager.connect() as conn:
            row = conn.execute(
                """
                SELECT
                    source_name,
                    last_success_at,
                    last_attempt_at,
                    status,
                    error_message,
                    stale_after_days
                FROM data_source_status
                WHERE source_name = ?
                """,
                [source_name],
            ).fetchone()

        if row is None:
            return {
                "source_name": source_name,
                "status": "never-run",
                "last_success_at": None,
                "last_attempt_at": None,
                "error_message": None,
                "stale_after_days": self._source_ttl_days(source_name),
                "is_stale": True,
            }

        last_success_at = row[1]
        ttl_days = int(row[5])
        is_stale = True
        if last_success_at is not None:
            stale_threshold = datetime.now(UTC) - timedelta(days=ttl_days)
            normalized_success = (
                last_success_at
                if last_success_at.tzinfo is not None
                else last_success_at.replace(tzinfo=UTC)
            )
            is_stale = normalized_success < stale_threshold

        return {
            "source_name": row[0],
            "last_success_at": str(last_success_at) if last_success_at else None,
            "last_attempt_at": str(row[2]) if row[2] else None,
            "status": row[3],
            "error_message": row[4],
            "stale_after_days": ttl_days,
            "is_stale": is_stale,
        }

    def get_all_source_statuses(self) -> list[dict[str, str | int | bool | None]]:
        known_sources = ["fred", "sec", "worldbank", "gdelt", "github", "openalex"]
        with self._db_manager.connect() as conn:
            rows = conn.execute(
                """
                SELECT source_name
                FROM data_source_status
                """
            ).fetchall()

        discovered = {str(row[0]) for row in rows}
        ordered_sources = known_sources + sorted(discovered - set(known_sources))
        return [self.get_source_status(source) for source in ordered_sources]

    def _upsert_sec_filings(self, conn, filings: list[SecFiling]) -> int:
        if not filings:
            return 0

        conn.executemany(
            """
            INSERT OR REPLACE INTO raw_company_filings (
                filing_id,
                cik,
                ticker,
                company_name,
                filing_type,
                filed_at,
                accession_number,
                filing_url,
                filing_text,
                extracted_summary,
                fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?)
            """,
            [
                (
                    filing.filing_id,
                    filing.cik,
                    filing.ticker,
                    filing.company_name,
                    filing.filing_type,
                    filing.filed_at,
                    filing.accession_number,
                    filing.filing_url,
                    filing.fetched_at,
                )
                for filing in filings
            ],
        )
        return len(filings)

    def _source_ttl_days(self, source_name: str) -> int:
        match source_name.lower():
            case "fred":
                return self._settings.ttl_fred_days
            case "sec":
                return self._settings.ttl_sec_days
            case "gdelt":
                return self._settings.ttl_gdelt_days
            case "github":
                return self._settings.ttl_github_days
            case "openalex":
                return self._settings.ttl_openalex_days
            case "worldbank":
                return self._settings.ttl_world_bank_days
            case _:
                return self._settings.ttl_sec_days
