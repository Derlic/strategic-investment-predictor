# Strategic Investment Predictor

A local-first, explainable investment research platform focused on S&P 500 companies in V1.

## What is implemented now
- FastAPI service scaffold with health endpoint
- Centralized configuration with environment variables
- Structured logging bootstrap
- DuckDB initialization helper
- Expanded baseline DuckDB schema for raw/normalized/ranking/explanation layers
- FRED ingestion connector with API endpoints
- Streamlit multi-page shell

## Quick start
1. Create and activate a Python 3.11+ environment.
2. Install dependencies:

```bash
pip install -e .
```

3. Copy env template:

```bash
copy .env.example .env
```

4. Run API:

```bash
uvicorn sip.api.main:app --reload
```

5. Run Streamlit:

```bash
streamlit run streamlit_app/Home.py
```

6. Optional: run local scheduler (blocking process):

```bash
python -m sip.cli.run_scheduler
```

## Project layout
- `src/sip` backend package
- `streamlit_app` dashboard app
- `data` local data and DuckDB file
- `overrides` CSV override files

## Current API endpoints
- `GET /health`
- `POST /ingest/fred`
- `POST /ingest/sec`
- `GET /ingest/status/{source_name}`
- `POST /features/refresh`
- `GET /features/latest`
- `GET /features/company/{ticker}`
- `POST /rankings/refresh`
- `GET /rankings`
- `GET /rankings/history`
- `GET /rankings/components/{ranking_id}`
- `GET /explain/theme/{theme_id}`
- `GET /explain/company/{ticker}`
- `POST /pipeline/run`
- `GET /pipeline/status`
- `GET /monitor/macro/latest`
- `GET /monitor/geopolitical/summary`
- `GET /monitor/technology/summary`
- `GET /monitor/backtest/history`

## Notes
- FRED ingestion requires `SIP_FRED_API_KEY` in `.env`.
- Default FRED series IDs are configured in `SIP_FRED_SERIES_IDS`.
- SEC ingestion requires `SIP_SEC_USER_AGENT` in `.env` (SEC requires contact info in User-Agent).
- Feature refresh computes deterministic macro and filing features into `feature_store`.
- Ranking refresh computes deterministic theme and company scores across short/medium/long horizons.
- Component-level contributions are persisted in `ranking_components` for explainability.
- Explanation endpoints generate grounded summaries from stored ranking/components and cache output in `explanation_cache`.

## Streamlit explorers
- Theme Explorer fetches theme rankings and can request grounded theme explanations.
- Company Explorer fetches company rankings/features and can request grounded company explanations.
- Macro Monitor includes full-pipeline run trigger, freshness status, and macro raw series table.
- Geopolitical/Technology/Backtest pages now call monitor endpoints and display live summaries.

## Scheduler and overrides
- Scheduler runs full pipeline using `SIP_SCHEDULER_CRON` (UTC cron format).
- Set `SIP_SCHEDULER_RUN_ON_START=true` to trigger one immediate run when scheduler starts.
- Manual theme overrides are loaded from `overrides/theme_overrides.csv`.
- Manual company-theme exposure overrides are loaded from `overrides/company_theme_overrides.csv`.
