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

## Notes
- FRED ingestion requires `SIP_FRED_API_KEY` in `.env`.
- Default FRED series IDs are configured in `SIP_FRED_SERIES_IDS`.
- SEC ingestion requires `SIP_SEC_USER_AGENT` in `.env` (SEC requires contact info in User-Agent).
- Feature refresh computes deterministic macro and filing features into `feature_store`.
