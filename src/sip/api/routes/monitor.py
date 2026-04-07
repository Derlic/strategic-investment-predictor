from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Query

from sip.core.settings import get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database

router = APIRouter(prefix="/monitor", tags=["monitor"])


def _db_manager() -> DuckDBManager:
    settings = get_settings()
    db_manager = DuckDBManager(settings)
    initialize_database(db_manager)
    return db_manager


@router.get("/macro/latest")
def macro_latest(limit: int = Query(default=50, ge=1, le=500)) -> dict[str, object]:
    db = _db_manager()
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT series_id, observation_date, value, units, fetched_at
            FROM raw_macro_series
            ORDER BY observation_date DESC
            LIMIT ?
            """,
            [limit],
        ).fetchall()

    items = [
        {
            "series_id": row[0],
            "observation_date": str(row[1]),
            "value": float(row[2]) if row[2] is not None else None,
            "units": row[3],
            "fetched_at": str(row[4]),
        }
        for row in rows
    ]
    return {"count": len(items), "items": items}


@router.get("/geopolitical/summary")
def geopolitical_summary(days: int = Query(default=30, ge=1, le=365)) -> dict[str, object]:
    db = _db_manager()
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT
                COALESCE(country_code, 'UNK') AS country_code,
                COUNT(*) AS event_count,
                AVG(COALESCE(tone, 0.0)) AS avg_tone,
                AVG(COALESCE(relevance, 0.0)) AS avg_relevance
            FROM raw_news_events
            WHERE published_at >= CURRENT_TIMESTAMP - (? * INTERVAL '1 day')
            GROUP BY country_code
            ORDER BY event_count DESC
            LIMIT 50
            """,
            [days],
        ).fetchall()

    items = [
        {
            "country_code": row[0],
            "event_count": int(row[1]),
            "avg_tone": float(row[2]),
            "avg_relevance": float(row[3]),
        }
        for row in rows
    ]
    return {"count": len(items), "items": items}


@router.get("/technology/summary")
def technology_summary(days: int = Query(default=90, ge=1, le=365)) -> dict[str, object]:
    db = _db_manager()
    with db.connect() as conn:
        github_rows = conn.execute(
            """
            SELECT topic, SUM(COALESCE(stars, 0)) AS total_stars, SUM(COALESCE(forks, 0)) AS total_forks
            FROM raw_github_signals
            WHERE signal_date >= CURRENT_DATE - (? * INTERVAL '1 day')
            GROUP BY topic
            ORDER BY total_stars DESC
            LIMIT 25
            """,
            [days],
        ).fetchall()

        research_rows = conn.execute(
            """
            SELECT topic, SUM(COALESCE(paper_count, 0)) AS total_papers, SUM(COALESCE(citation_count, 0)) AS total_citations
            FROM raw_research_signals
            WHERE signal_date >= CURRENT_DATE - (? * INTERVAL '1 day')
            GROUP BY topic
            ORDER BY total_papers DESC
            LIMIT 25
            """,
            [days],
        ).fetchall()

    github_items = [
        {
            "topic": row[0] or "unknown",
            "total_stars": int(row[1]),
            "total_forks": int(row[2]),
        }
        for row in github_rows
    ]
    research_items = [
        {
            "topic": row[0] or "unknown",
            "total_papers": int(row[1]),
            "total_citations": int(row[2]),
        }
        for row in research_rows
    ]

    return {
        "github_count": len(github_items),
        "research_count": len(research_items),
        "github": github_items,
        "research": research_items,
    }


@router.get("/backtest/history")
def backtest_history(limit: int = Query(default=200, ge=1, le=1000)) -> dict[str, object]:
    db = _db_manager()
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT entity_type, entity_id, horizon, score, confidence, scored_at
            FROM rankings
            ORDER BY scored_at DESC
            LIMIT ?
            """,
            [limit],
        ).fetchall()

    items = [
        {
            "entity_id": row[1],
            "score": float(row[3]),
            "confidence": float(row[4]),
            "scored_at": _format_timestamp_to_minute(row[5]),
        }
        for row in rows
    ]
    return {"count": len(items), "items": items}


def _format_timestamp_to_minute(value: object) -> str:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed.strftime("%Y-%m-%d %H:%M")
