from datetime import UTC, datetime

from sip.core.settings import Settings, get_settings
from sip.db.connection import DuckDBManager
from sip.db.schema import initialize_database
from sip.pipeline.orchestration.overrides import OverrideService


def test_override_service_applies_theme_and_company_rows(tmp_path) -> None:
    base = get_settings()
    db_manager = DuckDBManager(base)
    initialize_database(db_manager)

    overrides_dir = tmp_path / "overrides"
    overrides_dir.mkdir(parents=True, exist_ok=True)

    (overrides_dir / "theme_overrides.csv").write_text(
        "theme_id,theme_name,description,status,source\n"
        "theme-space,Space Systems,Orbital and launch systems,active,manual_override\n",
        encoding="utf-8",
    )
    (overrides_dir / "company_theme_overrides.csv").write_text(
        "ticker,theme_id,exposure_score,confidence,evidence_count,source\n"
        "RKLB,theme-space,80,75,3,manual_override\n",
        encoding="utf-8",
    )

    settings = Settings(
        SIP_DB_PATH=str(base.db_path),
        SIP_OVERRIDE_DIR=str(overrides_dir),
        SIP_OVERRIDE_THEMES_FILE="theme_overrides.csv",
        SIP_OVERRIDE_COMPANY_EXPOSURE_FILE="company_theme_overrides.csv",
    )

    service = OverrideService(settings=settings, db_manager=db_manager)
    result = service.apply_overrides()

    assert result["theme_rows_written"] == 1
    assert result["company_exposure_rows_written"] == 1

    with db_manager.connect() as conn:
        theme_row = conn.execute(
            "SELECT theme_name FROM industry_theme_map WHERE theme_id = 'theme-space'"
        ).fetchone()
        exposure_row = conn.execute(
            "SELECT ticker FROM company_theme_exposure WHERE theme_id = 'theme-space' ORDER BY computed_at DESC LIMIT 1"
        ).fetchone()

    assert theme_row is not None
    assert theme_row[0] == "Space Systems"
    assert exposure_row is not None
    assert exposure_row[0] == "RKLB"
