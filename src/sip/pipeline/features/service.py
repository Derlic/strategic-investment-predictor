from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import uuid4

from sip.db.connection import DuckDBManager
from sip.pipeline.features.models import FeatureRunResult


class FeatureEngineeringService:
    def __init__(self, db_manager: DuckDBManager) -> None:
        self._db_manager = db_manager

    def refresh_features(self) -> FeatureRunResult:
        run_id = str(uuid4())
        started_at = datetime.now(UTC)

        with self._db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO run_metadata (run_id, run_started_at, run_type, status, notes)
                VALUES (?, ?, 'feature_refresh', 'running', 'macro+filing')
                """,
                [run_id, started_at],
            )

            try:
                records_written = 0
                records_written += self._write_macro_features(conn, run_id)
                records_written += self._write_world_bank_macro_features(conn, run_id)
                records_written += self._write_filing_features(conn, run_id)

                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'succeeded'
                    WHERE run_id = ?
                    """,
                    [datetime.now(UTC), run_id],
                )
                return FeatureRunResult(run_id=run_id, status="succeeded", records_written=records_written)
            except Exception as exc:
                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'failed', notes = ?
                    WHERE run_id = ?
                    """,
                    [datetime.now(UTC), str(exc), run_id],
                )
                return FeatureRunResult(
                    run_id=run_id,
                    status="failed",
                    records_written=0,
                    error_message=str(exc),
                )

    def get_latest_features(self, entity_type: str | None = None, limit: int = 100) -> list[dict[str, str | float]]:
        query = """
            SELECT
                entity_type,
                entity_id,
                feature_name,
                feature_value,
                feature_ts,
                source,
                run_id
            FROM feature_store
        """
        params: list[object] = []

        if entity_type:
            query += " WHERE entity_type = ?"
            params.append(entity_type)

        query += " ORDER BY feature_ts DESC LIMIT ?"
        params.append(limit)

        with self._db_manager.connect() as conn:
            rows = conn.execute(query, params).fetchall()

        return [
            {
                "entity_type": row[0],
                "entity_id": row[1],
                "feature_name": row[2],
                "feature_value": float(row[3]) if row[3] is not None else 0.0,
                "feature_ts": str(row[4]),
                "source": row[5],
                "run_id": row[6],
            }
            for row in rows
        ]

    def get_company_features(self, ticker: str, limit: int = 50) -> list[dict[str, str | float]]:
        with self._db_manager.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    entity_type,
                    entity_id,
                    feature_name,
                    feature_value,
                    feature_ts,
                    source,
                    run_id
                FROM feature_store
                WHERE entity_type = 'company' AND entity_id = ?
                ORDER BY feature_ts DESC
                LIMIT ?
                """,
                [ticker.upper(), limit],
            ).fetchall()

        return [
            {
                "entity_type": row[0],
                "entity_id": row[1],
                "feature_name": row[2],
                "feature_value": float(row[3]) if row[3] is not None else 0.0,
                "feature_ts": str(row[4]),
                "source": row[5],
                "run_id": row[6],
            }
            for row in rows
        ]

    def _write_macro_features(self, conn, run_id: str) -> int:
        records = 0
        as_of = datetime.now(UTC)

        # CPI YoY approximation: latest value vs latest value at least 365 days earlier.
        cpi_rows = conn.execute(
            """
            SELECT observation_date, value
            FROM raw_macro_series
            WHERE series_id = 'CPIAUCSL' AND value IS NOT NULL
            ORDER BY observation_date DESC
            """
        ).fetchall()
        if cpi_rows:
            latest_date, latest_value = cpi_rows[0]
            previous_candidates = [row for row in cpi_rows if (latest_date - row[0]).days >= 365]
            if previous_candidates:
                prev_value = previous_candidates[0][1]
                inflation_yoy = ((latest_value - prev_value) / prev_value) * 100 if prev_value else 0.0
                self._insert_feature(
                    conn=conn,
                    feature_id=self._feature_id(run_id, "macro", "US", "inflation_yoy_pct"),
                    entity_type="macro",
                    entity_id="US",
                    feature_name="inflation_yoy_pct",
                    feature_value=inflation_yoy,
                    feature_ts=as_of,
                    source="fred",
                    run_id=run_id,
                )
                records += 1

        # Rates and labor features from latest observations.
        for series_id, feature_name in [
            ("FEDFUNDS", "policy_rate_pct"),
            ("UNRATE", "unemployment_rate_pct"),
            ("DGS10", "treasury_10y_pct"),
        ]:
            row = conn.execute(
                """
                SELECT value
                FROM raw_macro_series
                WHERE series_id = ? AND value IS NOT NULL
                ORDER BY observation_date DESC
                LIMIT 1
                """,
                [series_id],
            ).fetchone()
            if row is None:
                continue

            self._insert_feature(
                conn=conn,
                feature_id=self._feature_id(run_id, "macro", "US", feature_name),
                entity_type="macro",
                entity_id="US",
                feature_name=feature_name,
                feature_value=float(row[0]),
                feature_ts=as_of,
                source="fred",
                run_id=run_id,
            )
            records += 1

        # Yield spread = 10y - fed funds from latest values.
        ten_year = conn.execute(
            """
            SELECT value
            FROM raw_macro_series
            WHERE series_id = 'DGS10' AND value IS NOT NULL
            ORDER BY observation_date DESC
            LIMIT 1
            """
        ).fetchone()
        fed_funds = conn.execute(
            """
            SELECT value
            FROM raw_macro_series
            WHERE series_id = 'FEDFUNDS' AND value IS NOT NULL
            ORDER BY observation_date DESC
            LIMIT 1
            """
        ).fetchone()
        if ten_year and fed_funds:
            spread = float(ten_year[0]) - float(fed_funds[0])
            self._insert_feature(
                conn=conn,
                feature_id=self._feature_id(run_id, "macro", "US", "yield_spread_10y_ff_pct"),
                entity_type="macro",
                entity_id="US",
                feature_name="yield_spread_10y_ff_pct",
                feature_value=spread,
                feature_ts=as_of,
                source="fred",
                run_id=run_id,
            )
            records += 1

        return records

    def _write_filing_features(self, conn, run_id: str) -> int:
        as_of = datetime.now(UTC)
        rows = conn.execute(
            """
            SELECT
                ticker,
                COUNT(*) AS filing_count_365d,
                SUM(CASE WHEN filing_type = '8-K' THEN 1 ELSE 0 END) AS filing_8k_count,
                MAX(filed_at) AS latest_filed_at
            FROM raw_company_filings
            WHERE filed_at >= CURRENT_DATE - INTERVAL '365 days'
            GROUP BY ticker
            """
        ).fetchall()

        records = 0
        for ticker, filing_count, filing_8k_count, latest_filed_at in rows:
            if not ticker:
                continue
            count_val = int(filing_count or 0)
            eight_k_ratio = (float(filing_8k_count or 0) / count_val) if count_val > 0 else 0.0
            recency_days = float((datetime.now(UTC).date() - latest_filed_at).days) if latest_filed_at else 9999.0

            for feature_name, feature_value in [
                ("filing_count_365d", float(count_val)),
                ("filing_8k_ratio", eight_k_ratio),
                ("filing_recency_days", recency_days),
            ]:
                self._insert_feature(
                    conn=conn,
                    feature_id=self._feature_id(run_id, "company", ticker, feature_name),
                    entity_type="company",
                    entity_id=ticker,
                    feature_name=feature_name,
                    feature_value=feature_value,
                    feature_ts=as_of,
                    source="sec",
                    run_id=run_id,
                )
                records += 1

        return records

    def _write_world_bank_macro_features(self, conn, run_id: str) -> int:
        as_of = datetime.now(UTC)
        world_bank_map = {
            "NY.GDP.MKTP.KD.ZG": "gdp_growth_pct",
            "FP.CPI.TOTL.ZG": "wb_inflation_pct",
            "NE.EXP.GNFS.ZS": "exports_share_gdp_pct",
            "NE.IMP.GNFS.ZS": "imports_share_gdp_pct",
        }
        records = 0

        for indicator_code, feature_name in world_bank_map.items():
            row = conn.execute(
                """
                SELECT value
                FROM raw_macro_series
                WHERE series_id IN (?, ?)
                  AND value IS NOT NULL
                ORDER BY observation_date DESC
                LIMIT 1
                """,
                [f"WB:USA:{indicator_code}", f"WB:US:{indicator_code}"],
            ).fetchone()
            if row is None:
                continue

            self._insert_feature(
                conn=conn,
                feature_id=self._feature_id(run_id, "macro", "US", feature_name),
                entity_type="macro",
                entity_id="US",
                feature_name=feature_name,
                feature_value=float(row[0]),
                feature_ts=as_of,
                source="worldbank",
                run_id=run_id,
            )
            records += 1

        return records

    def _insert_feature(
        self,
        conn,
        feature_id: str,
        entity_type: str,
        entity_id: str,
        feature_name: str,
        feature_value: float,
        feature_ts: datetime,
        source: str,
        run_id: str,
    ) -> None:
        conn.execute(
            """
            INSERT OR REPLACE INTO feature_store (
                feature_id,
                entity_type,
                entity_id,
                feature_name,
                feature_value,
                feature_ts,
                source,
                run_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                feature_id,
                entity_type,
                entity_id,
                feature_name,
                feature_value,
                feature_ts,
                source,
                run_id,
            ],
        )

    def _feature_id(self, run_id: str, entity_type: str, entity_id: str, feature_name: str) -> str:
        digest = hashlib.sha1(f"{run_id}|{entity_type}|{entity_id}|{feature_name}".encode("utf-8")).hexdigest()
        return digest
