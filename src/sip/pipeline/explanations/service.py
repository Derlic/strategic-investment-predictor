from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx

from sip.core.settings import Settings
from sip.db.connection import DuckDBManager
from sip.pipeline.explanations.models import ExplanationResult


class ExplanationService:
    def __init__(
        self,
        settings: Settings,
        db_manager: DuckDBManager,
        client: httpx.Client | None = None,
    ) -> None:
        self._settings = settings
        self._db_manager = db_manager
        self._client = client or httpx.Client(timeout=float(settings.explanation_timeout_seconds))

    def explain_theme(
        self,
        theme_id: str,
        horizon: str = "medium",
        explanation_type: str = "summary",
        use_cache: bool = True,
    ) -> ExplanationResult:
        resolved_theme = self._resolve_theme_name(theme_id)
        return self._explain_entity(
            entity_type="theme",
            entity_id=resolved_theme,
            horizon=horizon,
            explanation_type=explanation_type,
            use_cache=use_cache,
        )

    def explain_company(
        self,
        ticker: str,
        horizon: str = "medium",
        explanation_type: str = "summary",
        use_cache: bool = True,
    ) -> ExplanationResult:
        return self._explain_entity(
            entity_type="company",
            entity_id=ticker.upper(),
            horizon=horizon,
            explanation_type=explanation_type,
            use_cache=use_cache,
        )

    def _explain_entity(
        self,
        entity_type: str,
        entity_id: str,
        horizon: str,
        explanation_type: str,
        use_cache: bool,
    ) -> ExplanationResult:
        if use_cache:
            cached = self._get_cached_explanation(entity_type, entity_id, horizon, explanation_type)
            if cached is not None:
                return cached

        ranking_row = self._get_latest_ranking(entity_type, entity_id, horizon)
        if ranking_row is None:
            now = datetime.now(UTC).isoformat()
            return ExplanationResult(
                entity_type=entity_type,
                entity_id=entity_id,
                horizon=horizon,
                explanation_type=explanation_type,
                text="No ranking found yet for this entity and horizon. Run /rankings/refresh first.",
                model_name="grounded-template",
                cached=False,
                generated_at=now,
            )

        ranking_id, score, confidence, scored_at = ranking_row
        components = self._get_components(ranking_id)
        evidence = {
            "ranking_id": ranking_id,
            "score": score,
            "confidence": confidence,
            "scored_at": str(scored_at),
            "components": components,
        }

        prompt = self._build_prompt(
            entity_type=entity_type,
            entity_id=entity_id,
            horizon=horizon,
            explanation_type=explanation_type,
            evidence=evidence,
        )

        text, model_name = self._generate_text(prompt, evidence, explanation_type)
        generated_at = datetime.now(UTC)

        self._insert_cache(
            entity_type=entity_type,
            entity_id=entity_id,
            horizon=horizon,
            explanation_type=explanation_type,
            model_name=model_name,
            prompt_hash=self._hash_text(prompt),
            generated_text=text,
            grounded_evidence_json=json.dumps(evidence),
            generated_at=generated_at,
        )

        return ExplanationResult(
            entity_type=entity_type,
            entity_id=entity_id,
            horizon=horizon,
            explanation_type=explanation_type,
            text=text,
            model_name=model_name,
            cached=False,
            generated_at=generated_at.isoformat(),
        )

    def _get_cached_explanation(
        self,
        entity_type: str,
        entity_id: str,
        horizon: str,
        explanation_type: str,
    ) -> ExplanationResult | None:
        with self._db_manager.connect() as conn:
            row = conn.execute(
                """
                SELECT generated_text, model_name, generated_at
                FROM explanation_cache
                WHERE entity_type = ?
                  AND entity_id = ?
                  AND horizon = ?
                  AND explanation_type = ?
                ORDER BY generated_at DESC
                LIMIT 1
                """,
                [entity_type, entity_id, horizon, explanation_type],
            ).fetchone()

        if row is None:
            return None

        return ExplanationResult(
            entity_type=entity_type,
            entity_id=entity_id,
            horizon=horizon,
            explanation_type=explanation_type,
            text=row[0],
            model_name=row[1] or "grounded-template",
            cached=True,
            generated_at=str(row[2]),
        )

    def _get_latest_ranking(self, entity_type: str, entity_id: str, horizon: str):
        with self._db_manager.connect() as conn:
            row = conn.execute(
                """
                SELECT ranking_id, score, confidence, scored_at
                FROM rankings
                WHERE entity_type = ? AND entity_id = ? AND horizon = ?
                ORDER BY scored_at DESC
                LIMIT 1
                """,
                [entity_type, entity_id, horizon],
            ).fetchone()
        return row

    def _resolve_theme_name(self, theme_id_or_name: str) -> str:
        with self._db_manager.connect() as conn:
            row = conn.execute(
                """
                SELECT theme_name
                FROM industry_theme_map
                WHERE LOWER(theme_id) = LOWER(?) OR LOWER(theme_name) = LOWER(?)
                ORDER BY updated_at DESC
                LIMIT 1
                """,
                [theme_id_or_name, theme_id_or_name],
            ).fetchone()

        if row and row[0]:
            return str(row[0])

        cleaned = theme_id_or_name.strip().replace("_", " ").replace("-", " ")
        return " ".join(part.capitalize() for part in cleaned.split())

    def _get_components(self, ranking_id: str) -> list[dict[str, float | str]]:
        with self._db_manager.connect() as conn:
            rows = conn.execute(
                """
                SELECT component_name, component_value, component_weight, weighted_value, evidence_ref
                FROM ranking_components
                WHERE ranking_id = ?
                ORDER BY weighted_value DESC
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

    def _build_prompt(
        self,
        entity_type: str,
        entity_id: str,
        horizon: str,
        explanation_type: str,
        evidence: dict,
    ) -> str:
        return (
            "You are generating an explainable investment summary. "
            "Use only the evidence JSON values below. "
            "Do not invent metrics, events, or data sources. "
            "If evidence is insufficient, say so explicitly.\n\n"
            f"Entity Type: {entity_type}\n"
            f"Entity ID: {entity_id}\n"
            f"Horizon: {horizon}\n"
            f"Explanation Type: {explanation_type}\n"
            f"Evidence JSON:\n{json.dumps(evidence, indent=2)}\n\n"
            "Output format:\n"
            "1) Bull case (2-3 sentences)\n"
            "2) Bear case (2-3 sentences)\n"
            "3) Catalysts (3 bullets)\n"
            "4) Risks (3 bullets)\n"
            "5) Confidence rationale (1-2 sentences)"
        )

    def _generate_text(self, prompt: str, evidence: dict, explanation_type: str) -> tuple[str, str]:
        if self._settings.ollama_enabled:
            try:
                response = self._client.post(
                    f"{self._settings.ollama_base_url}/api/generate",
                    json={
                        "model": self._settings.ollama_model,
                        "prompt": prompt,
                        "stream": False,
                    },
                )
                response.raise_for_status()
                payload = response.json()
                llm_text = str(payload.get("response", "")).strip()
                if llm_text:
                    return llm_text, self._settings.ollama_model
            except Exception:
                # Fall through to deterministic template when Ollama is unavailable.
                pass

        return self._deterministic_summary(evidence, explanation_type), "grounded-template"

    def _deterministic_summary(self, evidence: dict, explanation_type: str) -> str:
        score = float(evidence.get("score", 0.0))
        confidence = float(evidence.get("confidence", 0.0))
        components = list(evidence.get("components", []))
        top = components[:3]
        bottom = sorted(components, key=lambda x: float(x.get("weighted_value", 0.0)))[:2]

        top_names = ", ".join(str(item.get("component_name", "")) for item in top) or "insufficient signals"
        risk_names = ", ".join(str(item.get("component_name", "")) for item in bottom) or "insufficient signals"

        return (
            f"Bull case: Current {explanation_type} signal is supported by score {score:.2f} with confidence {confidence:.2f}. "
            f"Top contributors are {top_names}.\n\n"
            f"Bear case: Weakness appears in {risk_names}, which may constrain upside if these components deteriorate. "
            "Signal quality remains dependent on available source coverage.\n\n"
            f"Catalysts:\n- Improvement in top contributors ({top_names}).\n"
            "- Additional confirming evidence from future ingestion runs.\n"
            "- Sustained consistency across short, medium, and long horizon scoring.\n\n"
            f"Risks:\n- Deterioration in {risk_names}.\n"
            "- Source staleness reducing feature freshness.\n"
            "- Low cross-source confirmation for current ranking state.\n\n"
            f"Confidence rationale: Confidence is {confidence:.2f} and reflects deterministic component coverage from stored ranking evidence."
        )

    def _insert_cache(
        self,
        entity_type: str,
        entity_id: str,
        horizon: str,
        explanation_type: str,
        model_name: str,
        prompt_hash: str,
        generated_text: str,
        grounded_evidence_json: str,
        generated_at: datetime,
    ) -> None:
        with self._db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO explanation_cache (
                    explanation_id,
                    entity_type,
                    entity_id,
                    horizon,
                    explanation_type,
                    model_name,
                    prompt_hash,
                    generated_text,
                    grounded_evidence_json,
                    generated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    str(uuid4()),
                    entity_type,
                    entity_id,
                    horizon,
                    explanation_type,
                    model_name,
                    prompt_hash,
                    generated_text,
                    grounded_evidence_json,
                    generated_at,
                ],
            )

    def _hash_text(self, text: str) -> str:
        return hashlib.sha1(text.encode("utf-8")).hexdigest()

    def close(self) -> None:
        self._client.close()
