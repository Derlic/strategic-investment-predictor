from __future__ import annotations

import duckdb

from sip.core.settings import Settings


class DuckDBManager:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def connect(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(str(self._settings.db_path))
