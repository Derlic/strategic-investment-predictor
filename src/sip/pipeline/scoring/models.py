from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ScoringRunResult:
    run_id: str
    status: str
    records_written: int
    error_message: str | None = None
