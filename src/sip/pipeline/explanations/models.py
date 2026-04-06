from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExplanationResult:
    entity_type: str
    entity_id: str
    horizon: str
    explanation_type: str
    text: str
    model_name: str
    cached: bool
    generated_at: str
