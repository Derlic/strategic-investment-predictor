from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="development", alias="SIP_ENV")
    log_level: str = Field(default="INFO", alias="SIP_LOG_LEVEL")

    api_host: str = Field(default="127.0.0.1", alias="SIP_API_HOST")
    api_port: int = Field(default=8000, alias="SIP_API_PORT")
    api_base_url: str = Field(default="http://127.0.0.1:8000", alias="SIP_API_BASE_URL")

    data_dir: Path = Field(default=Path("./data"), alias="SIP_DATA_DIR")
    db_path: Path = Field(default=Path("./data/sip.duckdb"), alias="SIP_DB_PATH")
    cache_dir: Path = Field(default=Path("./data/cache"), alias="SIP_CACHE_DIR")
    override_dir: Path = Field(default=Path("./overrides"), alias="SIP_OVERRIDE_DIR")

    ttl_fred_days: int = Field(default=7, alias="SIP_TTL_FRED_DAYS")
    ttl_sec_days: int = Field(default=3, alias="SIP_TTL_SEC_DAYS")
    ttl_gdelt_days: int = Field(default=2, alias="SIP_TTL_GDELT_DAYS")
    ttl_github_days: int = Field(default=7, alias="SIP_TTL_GITHUB_DAYS")
    ttl_openalex_days: int = Field(default=7, alias="SIP_TTL_OPENALEX_DAYS")
    ttl_world_bank_days: int = Field(default=14, alias="SIP_TTL_WORLD_BANK_DAYS")

    scheduler_enabled: bool = Field(default=True, alias="SIP_SCHEDULER_ENABLED")
    scheduler_cron: str = Field(default="0 2 * * *", alias="SIP_SCHEDULER_CRON")
    scheduler_run_on_start: bool = Field(default=False, alias="SIP_SCHEDULER_RUN_ON_START")

    override_themes_file: str = Field(default="theme_overrides.csv", alias="SIP_OVERRIDE_THEMES_FILE")
    override_company_exposure_file: str = Field(
        default="company_theme_overrides.csv",
        alias="SIP_OVERRIDE_COMPANY_EXPOSURE_FILE",
    )

    fred_api_key: str = Field(default="", alias="SIP_FRED_API_KEY")
    fred_base_url: str = Field(
        default="https://api.stlouisfed.org/fred/series/observations",
        alias="SIP_FRED_BASE_URL",
    )
    fred_series_ids: str = Field(
        default="CPIAUCSL,FEDFUNDS,UNRATE,DGS10",
        alias="SIP_FRED_SERIES_IDS",
    )

    world_bank_base_url: str = Field(
        default="https://api.worldbank.org/v2/country",
        alias="SIP_WORLD_BANK_BASE_URL",
    )
    world_bank_countries: str = Field(default="USA", alias="SIP_WORLD_BANK_COUNTRIES")
    world_bank_indicators: str = Field(
        default="NY.GDP.MKTP.KD.ZG,FP.CPI.TOTL.ZG,NE.EXP.GNFS.ZS,NE.IMP.GNFS.ZS",
        alias="SIP_WORLD_BANK_INDICATORS",
    )
    world_bank_per_series_limit: int = Field(default=200, alias="SIP_WORLD_BANK_PER_SERIES_LIMIT")

    sec_user_agent: str = Field(default="", alias="SIP_SEC_USER_AGENT")
    sec_ticker_url: str = Field(
        default="https://www.sec.gov/files/company_tickers.json",
        alias="SIP_SEC_TICKER_URL",
    )
    sec_submissions_base_url: str = Field(
        default="https://data.sec.gov/submissions",
        alias="SIP_SEC_SUBMISSIONS_BASE_URL",
    )
    sec_tickers: str = Field(
        default="AAPL,MSFT,NVDA,AMZN,GOOGL",
        alias="SIP_SEC_TICKERS",
    )
    sec_forms: str = Field(default="10-K,10-Q,8-K", alias="SIP_SEC_FORMS")
    sec_per_ticker_limit: int = Field(default=8, alias="SIP_SEC_PER_TICKER_LIMIT")

    ollama_enabled: bool = Field(default=True, alias="SIP_OLLAMA_ENABLED")
    ollama_base_url: str = Field(default="http://localhost:11434", alias="SIP_OLLAMA_BASE_URL")
    ollama_model: str = Field(default="qwen2.5:7b", alias="SIP_OLLAMA_MODEL")
    explanation_timeout_seconds: int = Field(default=30, alias="SIP_EXPLANATION_TIMEOUT_SECONDS")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    settings.override_dir.mkdir(parents=True, exist_ok=True)
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    return settings
