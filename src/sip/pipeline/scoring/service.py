from __future__ import annotations

from datetime import UTC, datetime, timedelta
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
                "scored_at": self._format_timestamp_to_minute(row[6]),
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
                "scored_at": self._format_timestamp_to_minute(row[6]),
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

        base_components = self._build_base_theme_components(macro)

        rows = conn.execute(
            """
            SELECT theme_id, theme_name
            FROM industry_theme_map
            WHERE status = 'active'
            ORDER BY theme_id
            """
        ).fetchall()

        inserted = 0
        for theme_id, theme_name in rows:
            display_name = self._normalize_theme_display_name(theme_name or theme_id)
            exposure_signals = self._get_theme_exposure_signals(conn, theme_id)
            theme_components = dict(base_components)
            theme_components.update(self._theme_component_adjustments(display_name, macro, exposure_signals))
            for horizon, weights in THEME_WEIGHTS.items():
                ranking_id = str(uuid4())
                score = self._weighted_sum(theme_components, weights)
                confidence, confidence_details = self._theme_confidence(
                    conn=conn,
                    macro=macro,
                    components=theme_components,
                    exposure_signals=exposure_signals,
                )
                scored_at = datetime.now(UTC)

                conn.execute(
                    """
                    INSERT INTO rankings (
                        ranking_id, entity_type, entity_id, horizon, score, confidence, scored_at
                    ) VALUES (?, 'theme', ?, ?, ?, ?, ?)
                    """,
                    [ranking_id, display_name, horizon, score, confidence, scored_at],
                )

                for component_name in THEME_COMPONENTS:
                    value = theme_components[component_name]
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
                            self._component_evidence_ref(component_name),
                        ],
                    )
                    inserted += 1

                for diagnostic_name, diagnostic_value in confidence_details.items():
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
                            diagnostic_name,
                            diagnostic_value,
                            1.0,
                            diagnostic_value,
                            "confidence:diagnostic",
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

    def _normalize_theme_display_name(self, value: str) -> str:
        cleaned = value.strip().replace("_", " ").replace("-", " ")
        return " ".join(part.capitalize() for part in cleaned.split())

    def _format_timestamp_to_minute(self, value: object) -> str:
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M")
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.strftime("%Y-%m-%d %H:%M")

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
        gdp_growth = macro.get("gdp_growth_pct", 2.0)

        inflation_score = self._clamp(100.0 - (abs(inflation - 2.0) * 15.0))
        policy_score = self._clamp(100.0 - (policy_rate * 8.0))
        labor_score = self._clamp(100.0 - (unemployment * 10.0))
        spread_score = self._clamp(50.0 + (spread * 20.0))
        growth_score = self._clamp(50.0 + (gdp_growth * 10.0))

        return (
            (inflation_score * 0.30)
            + (policy_score * 0.20)
            + (labor_score * 0.15)
            + (spread_score * 0.15)
            + (growth_score * 0.20)
        )

    def _build_base_theme_components(self, macro: dict[str, float]) -> dict[str, float]:
        inflation = macro.get("inflation_yoy_pct", 3.0)
        policy_rate = macro.get("policy_rate_pct", 4.0)
        unemployment = macro.get("unemployment_rate_pct", 4.0)
        spread = macro.get("yield_spread_10y_ff_pct", 0.0)
        gdp_growth = macro.get("gdp_growth_pct", 2.0)
        wb_inflation = macro.get("wb_inflation_pct", inflation)
        exports_share = macro.get("exports_share_gdp_pct", 20.0)
        imports_share = macro.get("imports_share_gdp_pct", 20.0)

        trade_balance = exports_share - imports_share
        stability = self._clamp(100.0 - (abs(inflation - 2.0) * 10.0) - (abs(spread) * 6.0))

        return {
            "macro_tailwind": self._macro_tailwind_score(macro),
            "geopolitical_support": self._clamp(50.0 + (trade_balance * 1.2) + (spread * 8.0)),
            "tech_momentum": self._clamp(45.0 + (gdp_growth * 6.0) + (spread * 4.0) - (policy_rate * 1.5)),
            "research_momentum": self._clamp(48.0 + (gdp_growth * 5.0) - (abs(wb_inflation - 2.0) * 3.0)),
            "developer_adoption": self._clamp(47.0 + (gdp_growth * 4.0) - (policy_rate * 1.0)),
            "media_attention": self._clamp(40.0 + (abs(inflation - 2.0) * 7.0) + (abs(trade_balance) * 0.5)),
            "persistence": stability,
        }

    def _theme_component_adjustments(
        self,
        theme_name: str,
        macro: dict[str, float],
        exposure_signals: dict[str, float],
    ) -> dict[str, float]:
        lowered = theme_name.lower()
        gdp_growth = macro.get("gdp_growth_pct", 2.0)
        wb_inflation = macro.get("wb_inflation_pct", macro.get("inflation_yoy_pct", 3.0))
        exports_share = macro.get("exports_share_gdp_pct", 20.0)
        exposure_score = exposure_signals.get("avg_exposure_score", 50.0)
        exposure_confidence = exposure_signals.get("avg_confidence", 50.0)
        exposure_evidence = exposure_signals.get("avg_evidence_count", 1.0)

        adjustments: dict[str, float] = {}
        adjustments["developer_adoption"] = self._clamp(42.0 + (exposure_score * 0.45))
        adjustments["research_momentum"] = self._clamp(40.0 + (exposure_confidence * 0.42))
        adjustments["persistence"] = self._clamp(45.0 + (exposure_evidence * 6.0))

        if any(token in lowered for token in ["technology", "software", "ai", "semiconductor", "cyber"]):
            adjustments["tech_momentum"] = self._clamp(48.0 + (gdp_growth * 6.0) + (exposure_score * 0.20))
            adjustments["developer_adoption"] = self._clamp(
                40.0 + (gdp_growth * 4.0) + (exposure_score * 0.40)
            )

        if any(token in lowered for token in ["health", "biotech", "pharma"]):
            adjustments["research_momentum"] = self._clamp(
                45.0 + (gdp_growth * 4.0) + (exposure_confidence * 0.35)
            )
            adjustments["persistence"] = self._clamp(52.0 - (wb_inflation * 1.5) + (exposure_evidence * 4.0))

        if any(token in lowered for token in ["utility", "energy", "commodity", "materials"]):
            adjustments["macro_tailwind"] = self._clamp(
                40.0 + (exports_share * 1.2) - (wb_inflation * 2.0) + (exposure_score * 0.22)
            )
            adjustments["media_attention"] = self._clamp(45.0 + (wb_inflation * 2.0))

        if any(token in lowered for token in ["real estate", "reit", "housing"]):
            policy_rate = macro.get("policy_rate_pct", 4.0)
            adjustments["macro_tailwind"] = self._clamp(
                62.0 - (policy_rate * 8.0) + (exposure_score * 0.15)
            )
            adjustments["persistence"] = self._clamp(48.0 - (policy_rate * 3.0) + (exposure_evidence * 5.0))

        if any(token in lowered for token in ["defense", "infrastructure", "industrial"]):
            adjustments["geopolitical_support"] = self._clamp(
                45.0 + (exports_share * 0.6) + (exposure_confidence * 0.25)
            )
            adjustments["persistence"] = self._clamp(48.0 + (gdp_growth * 2.0) + (exposure_evidence * 4.0))

        return adjustments

    def _weighted_sum(self, components: dict[str, float], weights: dict[str, float]) -> float:
        total = 0.0
        for key, weight in weights.items():
            total += components.get(key, 50.0) * weight
        return self._clamp(total)

    def _theme_confidence(
        self,
        conn,
        macro: dict[str, float],
        components: dict[str, float],
        exposure_signals: dict[str, float],
    ) -> tuple[float, dict[str, float]]:
        required_features = [
            "inflation_yoy_pct",
            "policy_rate_pct",
            "unemployment_rate_pct",
            "yield_spread_10y_ff_pct",
            "gdp_growth_pct",
            "wb_inflation_pct",
            "exports_share_gdp_pct",
            "imports_share_gdp_pct",
        ]

        available_required = sum(1 for feature_name in required_features if feature_name in macro)
        coverage = available_required / len(required_features)
        coverage_factor = coverage * coverage

        freshness_factor = self._source_freshness_factor(conn)
        recency_factor = self._macro_recency_factor(conn)
        exposure_factor = self._exposure_confidence_factor(exposure_signals)

        mean_deviation = sum(abs(value - 50.0) for value in components.values()) / max(len(components), 1)
        base_confidence = self._clamp(45.0 + (mean_deviation * 1.2))

        confidence = self._clamp(
            base_confidence * coverage_factor * freshness_factor * recency_factor * exposure_factor
        )
        diagnostics = {
            "confidence_base": base_confidence,
            "confidence_coverage_factor": coverage_factor * 100.0,
            "confidence_freshness_factor": freshness_factor * 100.0,
            "confidence_recency_factor": recency_factor * 100.0,
            "confidence_exposure_factor": exposure_factor * 100.0,
            "confidence_required_features_available": float(available_required),
            "confidence_required_features_total": float(len(required_features)),
        }
        return confidence, diagnostics

    def _get_theme_exposure_signals(self, conn, theme_id: str) -> dict[str, float]:
        row = conn.execute(
            """
            WITH latest AS (
                SELECT
                    ticker,
                    exposure_score,
                    confidence,
                    evidence_count,
                    computed_at,
                    ROW_NUMBER() OVER (PARTITION BY ticker, theme_id ORDER BY computed_at DESC) AS rn
                FROM company_theme_exposure
                WHERE theme_id = ?
            )
            SELECT
                AVG(COALESCE(exposure_score, 0.0)) AS avg_exposure_score,
                AVG(COALESCE(confidence, 0.0)) AS avg_confidence,
                AVG(COALESCE(evidence_count, 0.0)) AS avg_evidence_count,
                COUNT(*) AS company_count,
                MAX(computed_at) AS latest_computed_at
            FROM latest
            WHERE rn = 1
            """,
            [theme_id],
        ).fetchone()

        if row is None:
            return {
                "avg_exposure_score": 0.0,
                "avg_confidence": 0.0,
                "avg_evidence_count": 0.0,
                "company_count": 0.0,
                "age_days": 9999.0,
            }

        latest_ts = row[4]
        age_days = 9999.0
        if latest_ts is not None:
            normalized = latest_ts if latest_ts.tzinfo is not None else latest_ts.replace(tzinfo=UTC)
            age_days = max(0.0, (datetime.now(UTC) - normalized).total_seconds() / 86400.0)

        return {
            "avg_exposure_score": float(row[0] or 0.0),
            "avg_confidence": float(row[1] or 0.0),
            "avg_evidence_count": float(row[2] or 0.0),
            "company_count": float(row[3] or 0.0),
            "age_days": age_days,
        }

    def _exposure_confidence_factor(self, exposure_signals: dict[str, float]) -> float:
        company_count = exposure_signals.get("company_count", 0.0)
        avg_confidence = exposure_signals.get("avg_confidence", 0.0)
        avg_evidence = exposure_signals.get("avg_evidence_count", 0.0)
        age_days = exposure_signals.get("age_days", 9999.0)

        if company_count <= 0:
            return 0.25

        confidence_quality = self._clamp(avg_confidence / 100.0, 0.20, 1.0)
        evidence_quality = self._clamp((avg_evidence / 4.0), 0.25, 1.0)
        density_quality = self._clamp(company_count / 5.0, 0.35, 1.0)

        if age_days <= 7:
            recency_quality = 1.0
        elif age_days <= 30:
            recency_quality = 0.70
        else:
            recency_quality = 0.45

        return self._clamp(confidence_quality * evidence_quality * density_quality * recency_quality, 0.20, 1.0)

    def _source_freshness_factor(self, conn) -> float:
        rows = conn.execute(
            """
            SELECT source_name, last_success_at, status, stale_after_days
            FROM data_source_status
            WHERE source_name IN ('fred', 'worldbank')
            """
        ).fetchall()
        by_source = {str(row[0]).lower(): row for row in rows}

        factors: list[float] = []
        now = datetime.now(UTC)
        for source_name in ["fred", "worldbank"]:
            row = by_source.get(source_name)
            if row is None:
                factors.append(0.20)
                continue

            last_success_at = row[1]
            status = str(row[2] or "")
            stale_after_days = int(row[3] or 0)

            if status != "succeeded" or last_success_at is None:
                factors.append(0.20)
                continue

            normalized_success = (
                last_success_at if last_success_at.tzinfo is not None else last_success_at.replace(tzinfo=UTC)
            )
            stale_threshold = now - timedelta(days=stale_after_days)
            factors.append(1.0 if normalized_success >= stale_threshold else 0.40)

        return min(factors) if factors else 0.20

    def _macro_recency_factor(self, conn) -> float:
        row = conn.execute(
            """
            SELECT MAX(feature_ts)
            FROM feature_store
            WHERE entity_type = 'macro' AND entity_id = 'US'
            """
        ).fetchone()
        latest_ts = row[0] if row else None
        if latest_ts is None:
            return 0.20

        normalized = latest_ts if latest_ts.tzinfo is not None else latest_ts.replace(tzinfo=UTC)
        age_days = (datetime.now(UTC) - normalized).total_seconds() / 86400.0
        if age_days <= 3:
            return 1.0
        if age_days <= 7:
            return 0.80
        if age_days <= 14:
            return 0.60
        return 0.35

    def _component_evidence_ref(self, component_name: str) -> str:
        evidence_map = {
            "macro_tailwind": "features:inflation_yoy_pct,policy_rate_pct,unemployment_rate_pct,yield_spread_10y_ff_pct,gdp_growth_pct",
            "geopolitical_support": "features:exports_share_gdp_pct,imports_share_gdp_pct,yield_spread_10y_ff_pct",
            "tech_momentum": "features:gdp_growth_pct,yield_spread_10y_ff_pct,policy_rate_pct",
            "research_momentum": "features:gdp_growth_pct,wb_inflation_pct",
            "developer_adoption": "features:gdp_growth_pct,policy_rate_pct",
            "media_attention": "features:inflation_yoy_pct,exports_share_gdp_pct,imports_share_gdp_pct",
            "persistence": "features:inflation_yoy_pct,yield_spread_10y_ff_pct",
        }
        return evidence_map.get(component_name, "features:unknown")

    def _company_confidence(self, filing_count: float, recency_days: float) -> float:
        count_component = self._clamp((filing_count / 10.0) * 100.0)
        recency_component = self._clamp(100.0 - (recency_days * 0.3))
        return self._clamp((count_component * 0.6) + (recency_component * 0.4))

    def _clamp(self, value: float, lo: float = 0.0, hi: float = 100.0) -> float:
        return max(lo, min(hi, value))
