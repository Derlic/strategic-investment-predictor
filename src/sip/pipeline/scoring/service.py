from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sip.db.connection import DuckDBManager
from sip.pipeline.scoring.models import ScoringRunResult

THEME_COMPONENTS = [
    "macro_tailwind",
    "geopolitical_support",
    "tech_momentum",
    "research_momentum",
    "developer_adoption",
    "media_attention",
    "persistence",
]

THEME_WEIGHTS = {
    "short": {
        "macro_tailwind": 0.15,
        "geopolitical_support": 0.20,
        "tech_momentum": 0.20,
        "research_momentum": 0.10,
        "developer_adoption": 0.20,
        "media_attention": 0.10,
        "persistence": 0.05,
    },
    "medium": {
        "macro_tailwind": 0.20,
        "geopolitical_support": 0.15,
        "tech_momentum": 0.18,
        "research_momentum": 0.12,
        "developer_adoption": 0.15,
        "media_attention": 0.05,
        "persistence": 0.15,
    },
    "long": {
        "macro_tailwind": 0.22,
        "geopolitical_support": 0.10,
        "tech_momentum": 0.12,
        "research_momentum": 0.20,
        "developer_adoption": 0.10,
        "media_attention": 0.03,
        "persistence": 0.23,
    },
}

COMPANY_COMPONENTS = [
    "filing_activity",
    "catalyst_signal",
    "filing_recency",
    "business_quality",
    "risk_penalty",
]

COMPANY_WEIGHTS = {
    "short": {
        "filing_activity": 0.28,
        "catalyst_signal": 0.30,
        "filing_recency": 0.22,
        "business_quality": 0.10,
        "risk_penalty": -0.10,
    },
    "medium": {
        "filing_activity": 0.26,
        "catalyst_signal": 0.18,
        "filing_recency": 0.18,
        "business_quality": 0.28,
        "risk_penalty": -0.10,
    },
    "long": {
        "filing_activity": 0.16,
        "catalyst_signal": 0.10,
        "filing_recency": 0.14,
        "business_quality": 0.50,
        "risk_penalty": -0.10,
    },
}


class ScoringService:
    def __init__(self, db_manager: DuckDBManager) -> None:
        self._db_manager = db_manager

    def refresh_rankings(self) -> ScoringRunResult:
        run_id = str(uuid4())
        started_at = datetime.now(UTC)

        with self._db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO run_metadata (run_id, run_started_at, run_type, status, notes)
                VALUES (?, ?, 'score_rankings', 'running', 'theme+company')
                """,
                [run_id, started_at],
            )

            try:
                records_written = 0
                records_written += self._score_themes(conn, run_id)
                records_written += self._score_companies(conn, run_id)

                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'succeeded'
                    WHERE run_id = ?
                    """,
                    [datetime.now(UTC), run_id],
                )
                return ScoringRunResult(run_id=run_id, status="succeeded", records_written=records_written)
            except Exception as exc:
                conn.execute(
                    """
                    UPDATE run_metadata
                    SET run_finished_at = ?, status = 'failed', notes = ?
                    WHERE run_id = ?
                    """,
                    [datetime.now(UTC), str(exc), run_id],
                )
                return ScoringRunResult(
                    run_id=run_id,
                    status="failed",
                    records_written=0,
                    error_message=str(exc),
                )

    def get_rankings(
        self,
        entity_type: str | None = None,
        horizon: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, str | float]]:
        query = """
            SELECT ranking_id, entity_type, entity_id, horizon, score, confidence, scored_at
            FROM rankings
        """
        clauses: list[str] = []
        params: list[object] = []

        if entity_type:
            clauses.append("entity_type = ?")
            params.append(entity_type)
        if horizon:
            clauses.append("horizon = ?")
            params.append(horizon)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        query += " ORDER BY scored_at DESC, score DESC LIMIT ?"
        params.append(limit)

        with self._db_manager.connect() as conn:
            rows = conn.execute(query, params).fetchall()

        return [
            {
                "ranking_id": row[0],
                "entity_type": row[1],
                "entity_id": row[2],
                "horizon": row[3],
                "score": float(row[4]),
                "confidence": float(row[5]),
                "scored_at": str(row[6]),
            }
            for row in rows
        ]

    def get_ranking_history(self, entity_type: str, entity_id: str, limit: int = 50) -> list[dict[str, str | float]]:
        with self._db_manager.connect() as conn:
            rows = conn.execute(
                """
                SELECT ranking_id, entity_type, entity_id, horizon, score, confidence, scored_at
                FROM rankings
                WHERE entity_type = ? AND entity_id = ?
                ORDER BY scored_at DESC
                LIMIT ?
                """,
                [entity_type, entity_id, limit],
            ).fetchall()

        return [
            {
                "ranking_id": row[0],
                "entity_type": row[1],
                "entity_id": row[2],
                "horizon": row[3],
                "score": float(row[4]),
                "confidence": float(row[5]),
                "scored_at": str(row[6]),
            }
            for row in rows
        ]

    def get_ranking_components(self, ranking_id: str) -> list[dict[str, str | float]]:
        with self._db_manager.connect() as conn:
            rows = conn.execute(
                """
                SELECT component_name, component_value, component_weight, weighted_value, evidence_ref
                FROM ranking_components
                WHERE ranking_id = ?
                ORDER BY component_name ASC
                """,
                [ranking_id],
            ).fetchall()

        return [
            {
                "component_name": row[0],
                "component_value": float(row[1]) if row[1] is not None else 0.0,
                "component_weight": float(row[2]) if row[2] is not None else 0.0,
                "weighted_value": float(row[3]) if row[3] is not None else 0.0,
                "evidence_ref": row[4] or "",
            }
            for row in rows
        ]

    def _score_themes(self, conn, run_id: str) -> int:
        self._bootstrap_default_themes(conn)
        macro = self._get_latest_macro_features(conn)

        macro_tailwind = self._macro_tailwind_score(macro)
        base_components = {
            "macro_tailwind": macro_tailwind,
            "geopolitical_support": 50.0,
            "tech_momentum": 50.0,
            "research_momentum": 50.0,
            "developer_adoption": 50.0,
            "media_attention": 50.0,
            "persistence": 55.0,
        }

        rows = conn.execute(
            """
            SELECT theme_id
            FROM industry_theme_map
            WHERE status = 'active'
            ORDER BY theme_id
            """
        ).fetchall()

        inserted = 0
        for (theme_id,) in rows:
            for horizon, weights in THEME_WEIGHTS.items():
                ranking_id = str(uuid4())
                score = self._weighted_sum(base_components, weights)
                confidence = self._theme_confidence(base_components)
                scored_at = datetime.now(UTC)

                conn.execute(
                    """
                    INSERT INTO rankings (
                        ranking_id, entity_type, entity_id, horizon, score, confidence, scored_at
                    ) VALUES (?, 'theme', ?, ?, ?, ?, ?)
                    """,
                    [ranking_id, theme_id, horizon, score, confidence, scored_at],
                )

                for component_name in THEME_COMPONENTS:
                    value = base_components[component_name]
                    weight = weights[component_name]
                    weighted = value * weight
                    conn.execute(
                        """
                        INSERT INTO ranking_components (
                            component_id, ranking_id, component_name, component_value,
                            component_weight, weighted_value, evidence_ref
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            str(uuid4()),
                            ranking_id,
                            component_name,
                            value,
                            weight,
                            weighted,
                            f"feature_store:{component_name}",
                        ],
                    )
                    inserted += 1
                inserted += 1

        return inserted

    def _score_companies(self, conn, run_id: str) -> int:
        company_rows = conn.execute(
            """
            WITH latest AS (
                SELECT
                    entity_id,
                    feature_name,
                    feature_value,
                    ROW_NUMBER() OVER (
                        PARTITION BY entity_id, feature_name
                        ORDER BY feature_ts DESC
                    ) AS rn
                FROM feature_store
                WHERE entity_type = 'company'
            )
            SELECT
                entity_id,
                MAX(CASE WHEN feature_name = 'filing_count_365d' THEN feature_value END) AS filing_count_365d,
                MAX(CASE WHEN feature_name = 'filing_8k_ratio' THEN feature_value END) AS filing_8k_ratio,
                MAX(CASE WHEN feature_name = 'filing_recency_days' THEN feature_value END) AS filing_recency_days
            FROM latest
            WHERE rn = 1
            GROUP BY entity_id
            """
        ).fetchall()

        inserted = 0
        for ticker, filing_count, filing_8k_ratio, filing_recency_days in company_rows:
            filing_count_val = float(filing_count or 0.0)
            ratio_val = float(filing_8k_ratio or 0.0)
            recency_days = float(filing_recency_days or 9999.0)

            components = {
                "filing_activity": self._clamp((filing_count_val / 12.0) * 100.0),
                "catalyst_signal": self._clamp(ratio_val * 100.0),
                "filing_recency": self._clamp(100.0 - (recency_days * 0.5)),
                "business_quality": self._clamp(55.0 + (filing_count_val * 1.5)),
                "risk_penalty": self._clamp(recency_days / 3.0),
            }

            for horizon, weights in COMPANY_WEIGHTS.items():
                ranking_id = str(uuid4())
                score = self._weighted_sum(components, weights)
                confidence = self._company_confidence(filing_count_val, recency_days)
                scored_at = datetime.now(UTC)

                conn.execute(
                    """
                    INSERT INTO rankings (
                        ranking_id, entity_type, entity_id, horizon, score, confidence, scored_at
                    ) VALUES (?, 'company', ?, ?, ?, ?, ?)
                    """,
                    [ranking_id, ticker, horizon, score, confidence, scored_at],
                )

                for component_name in COMPANY_COMPONENTS:
                    value = components[component_name]
                    weight = weights[component_name]
                    weighted = value * weight
                    conn.execute(
                        """
                        INSERT INTO ranking_components (
                            component_id, ranking_id, component_name, component_value,
                            component_weight, weighted_value, evidence_ref
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            str(uuid4()),
                            ranking_id,
                            component_name,
                            value,
                            weight,
                            weighted,
                            f"feature_store:{component_name}",
                        ],
                    )
                    inserted += 1
                inserted += 1

        return inserted

    def _bootstrap_default_themes(self, conn) -> None:
        existing = conn.execute("SELECT COUNT(*) FROM industry_theme_map").fetchone()
        if existing and int(existing[0]) > 0:
            return

        now = datetime.now(UTC)
        defaults = [
            ("theme-ai-infra", "AI Infrastructure", "Semis, cloud, model infra"),
            ("theme-cybersecurity", "Cybersecurity", "Security software and infrastructure"),
            ("theme-defense-tech", "Defense Technology", "Aerospace and strategic systems"),
            ("theme-clean-energy", "Clean Energy", "Grid, storage, and efficiency"),
            ("theme-health-ai", "Health AI", "Healthcare + AI enabled diagnostics"),
        ]
        conn.executemany(
            """
            INSERT INTO industry_theme_map (
                theme_id, theme_name, description, source, status, created_at, updated_at
            ) VALUES (?, ?, ?, 'bootstrap', 'active', ?, ?)
            """,
            [(theme_id, name, desc, now, now) for theme_id, name, desc in defaults],
        )

    def _get_latest_macro_features(self, conn) -> dict[str, float]:
        rows = conn.execute(
            """
            WITH latest AS (
                SELECT
                    feature_name,
                    feature_value,
                    ROW_NUMBER() OVER (
                        PARTITION BY feature_name
                        ORDER BY feature_ts DESC
                    ) AS rn
                FROM feature_store
                WHERE entity_type = 'macro' AND entity_id = 'US'
            )
            SELECT feature_name, feature_value
            FROM latest
            WHERE rn = 1
            """
        ).fetchall()
        return {row[0]: float(row[1]) for row in rows if row[1] is not None}

    def _macro_tailwind_score(self, macro: dict[str, float]) -> float:
        inflation = macro.get("inflation_yoy_pct", 3.0)
        policy_rate = macro.get("policy_rate_pct", 4.0)
        unemployment = macro.get("unemployment_rate_pct", 4.0)
        spread = macro.get("yield_spread_10y_ff_pct", 0.0)

        inflation_score = self._clamp(100.0 - (abs(inflation - 2.0) * 15.0))
        policy_score = self._clamp(100.0 - (policy_rate * 8.0))
        labor_score = self._clamp(100.0 - (unemployment * 10.0))
        spread_score = self._clamp(50.0 + (spread * 20.0))

        return (inflation_score * 0.35) + (policy_score * 0.25) + (labor_score * 0.20) + (spread_score * 0.20)

    def _weighted_sum(self, components: dict[str, float], weights: dict[str, float]) -> float:
        total = 0.0
        for key, weight in weights.items():
            total += components.get(key, 50.0) * weight
        return self._clamp(total)

    def _theme_confidence(self, components: dict[str, float]) -> float:
        non_default = sum(1 for value in components.values() if value not in (50.0, 55.0))
        return self._clamp(40.0 + (non_default / len(components)) * 60.0)

    def _company_confidence(self, filing_count: float, recency_days: float) -> float:
        count_component = self._clamp((filing_count / 10.0) * 100.0)
        recency_component = self._clamp(100.0 - (recency_days * 0.3))
        return self._clamp((count_component * 0.6) + (recency_component * 0.4))

    def _clamp(self, value: float, lo: float = 0.0, hi: float = 100.0) -> float:
        return max(lo, min(hi, value))
