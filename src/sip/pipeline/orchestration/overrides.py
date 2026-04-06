from __future__ import annotations

import csv
from datetime import UTC, datetime
from pathlib import Path

from sip.core.settings import Settings
from sip.db.connection import DuckDBManager


class OverrideService:
    def __init__(self, settings: Settings, db_manager: DuckDBManager) -> None:
        self._settings = settings
        self._db_manager = db_manager

    def apply_overrides(self) -> dict[str, int]:
        themes_written = self._apply_theme_overrides()
        exposure_written = self._apply_company_theme_overrides()
        return {
            "theme_rows_written": themes_written,
            "company_exposure_rows_written": exposure_written,
        }

    def _apply_theme_overrides(self) -> int:
        path = Path(self._settings.override_dir) / self._settings.override_themes_file
        if not path.exists():
            return 0

        now = datetime.now(UTC)
        rows_written = 0
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            with self._db_manager.connect() as conn:
                for row in reader:
                    theme_id = (row.get("theme_id") or "").strip()
                    theme_name = (row.get("theme_name") or "").strip()
                    if not theme_id or not theme_name:
                        continue
                    description = (row.get("description") or "").strip() or None
                    status = (row.get("status") or "active").strip() or "active"
                    source = (row.get("source") or "manual_override").strip() or "manual_override"

                    existing = conn.execute(
                        "SELECT created_at FROM industry_theme_map WHERE theme_id = ?",
                        [theme_id],
                    ).fetchone()
                    created_at = existing[0] if existing else now

                    conn.execute(
                        """
                        INSERT OR REPLACE INTO industry_theme_map (
                            theme_id,
                            theme_name,
                            description,
                            source,
                            status,
                            created_at,
                            updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        [theme_id, theme_name, description, source, status, created_at, now],
                    )
                    rows_written += 1

        return rows_written

    def _apply_company_theme_overrides(self) -> int:
        path = Path(self._settings.override_dir) / self._settings.override_company_exposure_file
        if not path.exists():
            return 0

        now = datetime.now(UTC)
        rows_written = 0
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            with self._db_manager.connect() as conn:
                for row in reader:
                    ticker = (row.get("ticker") or "").strip().upper()
                    theme_id = (row.get("theme_id") or "").strip()
                    if not ticker or not theme_id:
                        continue

                    exposure_score = float(row.get("exposure_score") or 0.0)
                    confidence = float(row.get("confidence") or 0.0)
                    evidence_count = int(float(row.get("evidence_count") or 0))
                    source = (row.get("source") or "manual_override").strip() or "manual_override"

                    conn.execute(
                        """
                        INSERT INTO company_theme_exposure (
                            ticker,
                            theme_id,
                            exposure_score,
                            confidence,
                            evidence_count,
                            source,
                            computed_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            ticker,
                            theme_id,
                            exposure_score,
                            confidence,
                            evidence_count,
                            source,
                            now,
                        ],
                    )
                    rows_written += 1

        return rows_written
