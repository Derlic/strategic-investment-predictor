# Project Brief: Local-First Geopolitical + Macro + Technology Investment Intelligence Platform

## 1. Goal
Build a fully free, investment research platform that identifies:
- future industries worth studying
- public companies worth investigating
- short-term and long-term investment opportunities

The system must combine:
- geopolitical signals
- macroeconomic signals
- technological progress signals
- public company fundamentals

This is NOT a trading bot.
This is an explainable research, scoring, and ranking engine.

---

## 2. Hard Requirements
1. All data sources must be free.
2. All APIs used must be free, but an OpenAI Plus Account is available
3. The full development stack must be free and open source.
4. The app must be deployable locally at zero cost.
5. Optional self-hosting is allowed, but no paid cloud dependency is required.
6. The platform must provide explainable outputs, not only opaque scores.

---

## 3. Primary Users
- solo retail investor
- long-term thematic investor
- macro-curious equity researcher
- technical founder building a personal investment intelligence system

---

## 4. Core User Stories
1. As a user, I want to see which industries/themes are gaining momentum.
2. As a user, I want to know which public companies have exposure to those themes.
3. As a user, I want to distinguish short-term catalysts from long-term structural tailwinds.
4. As a user, I want to inspect the evidence behind each score.
5. As a user, I want AI summaries that explain the reasoning in plain English.
6. As a user, I want the system to update from free public data on demand or on a local schedule.

---

## 5. Scope for V1
### In Scope
- public equities only
- US-listed companies first
- thematic industry ranking
- company ranking within themes
- local dashboard
- explainable scorecards
- local data ingestion pipelines
- local AI summaries

### Out of Scope
- automatic trade execution
- brokerage integration
- options/futures/crypto trading
- minute-by-minute intraday prediction
- portfolio optimization
- full fundamental model coverage for every global company

---

## 6. Time Horizons
Use these fixed definitions:
- short_term = 1 to 6 months
- medium_term = 6 to 24 months
- long_term = 2 to 10 years

---

## 7. Investment Logic
The platform should rank ideas based on:
- structural tailwinds
- improving signal momentum
- macro alignment
- geopolitical feasibility/risk
- technological adoption momentum
- company exposure to the theme
- company quality/fundamental support
- catalysts
- valuation or sentiment context
- explainability and confidence

---

## 8. Recommended Architecture
### Backend
- Python
- FastAPI

### Analytics / Storage
- DuckDB
- Parquet
- optional SQLite for app metadata

### Frontend
- Streamlit

### Local AI
- Ollama
- use a local open model for summarization, thesis generation, and evidence synthesis
- OpenAI Plus Account

### Scheduling
- simple local scheduler via cron / Windows Task Scheduler / Python APScheduler

---

## 9. Data Sources
### Macro / Economics
- FRED API
- World Bank Indicators API

### Public Company Fundamentals
- SEC EDGAR APIs for filings and XBRL data
- optional Alpha Vantage for selective enrichment only

### Geopolitics / News / Global Events
- GDELT

### Technology Signals
- GitHub REST API
- OpenAlex API

---

## 10. Data Model
Create the following logical tables in DuckDB.

### raw_macro_series
- source
- series_id
- country
- date
- value
- frequency
- metadata_json

### raw_news_events
- source
- event_id
- date
- country
- region
- theme
- entity
- tone
- article_count
- metadata_json

### raw_company_filings
- cik
- ticker
- filing_type
- filing_date
- accession_number
- extracted_metrics_json
- risk_factors_text
- business_description_text

### raw_market_data
- ticker
- date
- open
- high
- low
- close
- volume
- metadata_json

### raw_github_signals
- repo
- org
- topic
- date
- stars
- forks
- open_issues
- contributors_estimate
- release_count
- metadata_json

### raw_research_signals
- topic
- work_id
- publication_date
- citation_count
- institution
- concept_scores_json
- metadata_json

### industry_theme_map
- theme_id
- theme_name
- description
- keywords_json
- benchmark_tickers_json

### company_theme_exposure
- ticker
- theme_id
- exposure_score
- exposure_reason
- source_evidence_json

### feature_store
- entity_type
- entity_id
- feature_name
- feature_value
- as_of_date
- horizon
- provenance_json

### rankings
- entity_type
- entity_id
- horizon
- total_score
- confidence_score
- rank
- explanation_json

---

## 11. Pipeline Design
Implement the pipeline in layers:

### Layer 1: Ingestion
Write modular connectors for:
- fred_connector.py
- world_bank_connector.py
- sec_edgar_connector.py
- gdelt_connector.py
- github_connector.py
- openalex_connector.py
- alphavantage_connector.py

Each connector must:
- fetch data
- normalize schema
- write raw tables to DuckDB or Parquet
- handle rate limits
- support incremental updates
- log failures without breaking the full pipeline

### Layer 2: Normalization
Convert source-specific fields into common dimensions:
- time
- geography
- theme
- entity
- sentiment/tone
- momentum
- exposure

### Layer 3: Feature Engineering
Engineer features for:
- macro momentum
- sector sensitivity
- geopolitical risk
- policy support
- technology momentum
- research momentum
- open-source adoption
- company filing exposure
- catalyst intensity
- sentiment shift
- valuation proxy
- earnings quality proxy

### Layer 4: Scoring
Build explainable scoring functions for:
- theme scoring
- company scoring

### Layer 5: AI Explanation
Use local LLM to produce:
- theme summaries
- company thesis summaries
- bull case
- bear case
- short-term catalyst summary
- long-term thesis summary
- key risks
- confidence rationale

---

## 12. Scoring Framework
Create separate scores:

### Theme Score
Weighted components:
- macro_tailwind_score
- geopolitical_support_score
- geopolitical_risk_inverse_score
- technology_momentum_score
- research_momentum_score
- developer_adoption_score
- media_attention_score
- persistence_score

### Company Score
Weighted components:
- theme_exposure_score
- business_quality_score
- filing_signal_score
- earnings_quality_score
- catalyst_score
- valuation_context_score
- sentiment_shift_score
- risk_penalty

### Horizon-Specific Weights
Use different weights for each horizon.

#### Short-Term
Higher weight:
- catalysts
- sentiment change
- media tone shift
- recent filings
- near-term macro changes

#### Medium-Term
Balanced weight:
- adoption trends
- business execution
- policy/regulation trends
- market structure

#### Long-Term
Higher weight:
- structural tailwinds
- research momentum
- durable technology adoption
- capital intensity/barriers to entry
- company strategic positioning

---

## 13. Theme Discovery Engine
Implement a theme engine that:
1. collects keyword/topic signals from GDELT, OpenAlex, and GitHub
2. clusters related terms into themes
3. ranks themes by:
   - growth in mentions
   - persistence over time
   - cross-source reinforcement
   - investability
4. maps themes to related public companies

Examples of themes:
- AI infrastructure
- grid modernization
- cybersecurity
- industrial automation
- semiconductors
- nuclear supply chain
- robotics
- defense software
- obesity therapeutics
- climate adaptation
- logistics digitization

---

## 14. Company Mapping Logic
Map companies to themes using:
- SEC business descriptions
- filing text keyword matches
- segment disclosures
- revenue exposure mentions
- GitHub / developer ecosystem ties if relevant
- manually curated override table

Build a hybrid exposure score:
- text relevance
- filing frequency relevance
- directness of exposure
- evidence count
- confidence

---

## 15. Explainability Requirements
Every ranking output must show:
- total score
- component scores
- confidence score
- evidence sources
- top positive drivers
- top negative drivers
- why this matters for the chosen horizon

No black-box output without breakdown.

---

## 16. Local AI Design
Use Ollama for local inference.

Tasks for local model:
- summarize raw evidence
- compare short-term vs long-term thesis
- generate bull / bear case
- convert score breakdown into readable research notes
- produce “what changed recently?” summaries

Guardrails:
- never let the LLM invent metrics
- all summaries must be grounded in structured features or cited retrieved text
- numerical ranking must come from deterministic code, not the LLM

---

## 17. Dashboard Pages
Build these Streamlit pages:

### 1. Home
- latest pipeline status
- top ranked themes
- top ranked companies
- recent signal changes

### 2. Theme Explorer
- ranked list of themes
- theme score breakdown
- time-series charts
- related companies
- AI summary

### 3. Company Explorer
- company rank
- exposure themes
- filing-derived evidence
- catalyst/risk breakdown
- AI thesis summary

### 4. Macro Monitor
- rates, inflation, labor, growth, commodities
- regime classification
- country/sector filters

### 5. Geopolitical Monitor
- country/theme heatmap
- tone/events over time
- conflict/trade/regulation signal dashboard

### 6. Technology Monitor
- GitHub momentum
- research momentum
- topic emergence charts

### 7. Backtest / Review
- save historical rankings
- inspect whether previously high-ranked themes/companies performed well
- compare score drift over time

---

## 18. API Endpoints
Build FastAPI endpoints:

- GET /health
- POST /ingest/all
- POST /ingest/{source}
- GET /themes
- GET /themes/{theme_id}
- GET /companies
- GET /companies/{ticker}
- GET /rankings
- GET /rankings/history
- GET /signals/recent
- POST /explain/theme/{theme_id}
- POST /explain/company/{ticker}

---

## 19. Project Structure
Use this structure:

project_root/
  app/
    api/
    dashboard/
    pipelines/
    connectors/
    features/
    scoring/
    llm/
    utils/
  data/
    raw/
    processed/
    models/
  sql/
  notebooks/
  tests/
  configs/
  scripts/
  docs/

---

## 20. Engineering Principles
- local-first
- modular connectors
- deterministic scoring
- explainable outputs
- typed Python
- minimal dependencies
- graceful degradation if one API fails
- cache aggressively
- support manual reruns
- every transformation should be reproducible

---

## 21. Implementation Phases
### Phase 1: Foundation
- repo setup
- environment setup
- DuckDB schema
- FastAPI skeleton
- Streamlit skeleton
- config management
- logging

### Phase 2: Data Connectors
- implement FRED
- implement World Bank
- implement SEC EDGAR
- implement GDELT
- implement GitHub
- implement OpenAlex
- optional Alpha Vantage enrichment

### Phase 3: Feature Store
- build normalized tables
- engineer core features
- add theme extraction rules

### Phase 4: Ranking Engine
- theme ranking
- company ranking
- horizon weighting
- confidence scoring

### Phase 5: AI Layer
- Ollama integration
- grounded summarization
- thesis generation

### Phase 6: UI
- Streamlit pages
- charts
- filters
- evidence drill-down

### Phase 7: Evaluation
- historical snapshotting
- ranking review
- false positive analysis
- score calibration

---

## 22. Evaluation Metrics
Track:
- stability of top-ranked themes
- novelty of discovered themes
- precision of company-theme mapping
- explanation usefulness
- latency per refresh
- local resource usage
- historical hit rate of ranked outputs
- percent of rankings with sufficient evidence coverage

---

## 23. Risks and Mitigations
### Risk: Too many weak/noisy signals
Mitigation:
- cross-source confirmation
- minimum evidence thresholds
- confidence penalties

### Risk: LLM hallucination
Mitigation:
- deterministic scoring only
- grounded prompt templates
- no freeform numerical inference

### Risk: API rate limits
Mitigation:
- local caching
- incremental updates
- request scheduling
- source prioritization

### Risk: Theme mapping is inaccurate
Mitigation:
- manual review table
- confidence scoring
- evidence-based matching only

---

## 24. Suggested V1 Deliverable
A local app that can:
1. ingest free data from at least FRED, SEC EDGAR, GDELT, GitHub, and OpenAlex
2. rank 20 to 50 themes
3. rank 100 to 500 public companies within tracked themes
4. generate explainable short-term and long-term theses
5. run entirely on a local machine

---

## 25. Coding Instructions for Copilot
When generating code:
- use Python 3.11+
- prefer type hints everywhere
- use Pydantic for configs/schemas
- use DuckDB SQL for analytics
- separate raw ingestion from feature engineering
- write reusable connectors
- write tests for every connector and scoring module
- avoid hardcoding secrets
- use .env for API keys
- provide Makefile or task runner commands
- include README setup steps
- include sample local run instructions
- include example prompts for the local LLM layer

---

## 26. First Build Target
Start by implementing:
- project skeleton
- DuckDB initialization
- FRED connector
- SEC EDGAR connector
- GDELT connector
- GitHub connector
- OpenAlex connector
- basic feature store
- simple theme ranking
- simple company ranking
- Streamlit dashboard with Home, Theme Explorer, Company Explorer

Do not start with advanced forecasting or agentic automation.
Build the deterministic data foundation first.