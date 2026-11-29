# FinFortify AI — Protect. Predict. Prosper.

> **Open-source local-first financial intelligence platform** built on the [AFIS (AI Financial Intelligence System)](https://github.com/afild/AFIS) MIT codebase.
>
> **Local security verification build:** External AI is disabled regardless of environment credentials, and the launcher does not read secret files. Charts and icons are served locally with zero external CDN requests. Use a fresh disposable synthetic database via `AFIS_DATABASE_PATH` for verification.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-green.svg)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-Ridge%20Regression-orange.svg)](https://scikit-learn.org/)
[![NIST AI RMF](https://img.shields.io/badge/NIST%20AI%20RMF-1.0%20Aligned-blue.svg)](https://airc.nist.gov/RMF)

**FinFortify AI** empowers Small and Medium Enterprises (SMEs) with local-first financial intelligence. It ingests raw CSV transaction ledgers, applies Ridge Regression machine learning to project 12-month cash flow with 95% confidence bounds, simulates What-If revenue/expense scenarios in real time, and surfaces natural-language CFO insights with NIST AI RMF 1.0 governance auditing.

- **Repository:** https://github.com/ashishgit4/FinFortify-AI
- **Project Maintainer:** Ashish
- **Original Upstream Attribution:** Built on **AFIS** (`Copyright (c) 2026 AFILD`), preserved under the [MIT License](LICENSE).

---

## Quickstart (Portable Windows Setup)

1. Clone or copy the repository to your Windows machine:
   ```powershell
   git clone https://github.com/ashishgit4/FinFortify-AI.git
   cd FinFortify-AI
   ```
2. Run **`SETUP.bat`** to create `.venv` and install all dependencies automatically.
3. Run **`START.bat`** to start a persistent local server and open its dashboard. Closing the launcher does not stop the server. For a foreground server, use `.\.venv\Scripts\python.exe run.py` and keep that terminal open.
4. Open **`http://127.0.0.1:8000/static/index.html`** (or `http://localhost:8000/`) in your browser.
   For a different port, use `.\.venv\Scripts\python.exe run.py --background --port 8767`. Always use the URL printed by the launcher. Background logs are in `.temp/server.log`; an existing healthy server is reused. Stop it using its printed PID in Task Manager. Invalid ports or failed startup report an error instead of silently selecting another port.

For full installation, manual commands, and troubleshooting instructions, see [SETUP_GUIDE.md](SETUP_GUIDE.md).

---

## Core Architecture — Three Integrated Layers

![AFIS Three-Layer Architecture](docs/images/three_layers.png)

### Layer 1 — Data Organization (ETL Ingestion)
Receives CSV exports (`Date`, `Type`, `Amount`, `Category`, `Description`). Validates schema and calendar dates, detects duplicates and 10x statistical anomalies, logs governance events to the `audit_logs` table, and commits batches atomically to local SQLite (`afis_finance.db`).

### Layer 2 — Predictive Analytics (ML Forecasting + What-If Simulator)
Trains `scikit-learn` Ridge Regression models with seasonality (`sin`/`cos`) and trend features on historical monthly aggregates to project 12-month revenue, expenses, and net cash flow with 95% confidence intervals. The interactive **What-If Scenario Simulator** models revenue/expense percentage adjustments in under 500ms.

### Layer 3 — AI CFO Agent (Offline Heuristics + Governance)
Generates cash runway, burn rate, margin, and risk assessments locally via deterministic financial heuristics (`app/ai_agent/analyst.py` & `app/llm_client.py`) with zero paid API dependency.

---

## REST API Surface

| Endpoint | Method | Description |
|---|---|---|
| `/` | `GET` | Redirects to the FinFortify AI Dashboard (`/static/index.html`) |
| `/api/kpis` | `GET` | Current KPIs: cash balance, burn rate, runway, net profit margin |
| `/api/transactions` | `GET` | Latest 100 transactions from SQLite |
| `/api/ingest` | `POST` | Upload CSV ledger (<= 100 MB) — triggers ETL validation and model retraining |
| `/api/forecast` | `GET` | 12-month Ridge Regression projections with confidence bounds |
| `/api/forecast/whatif` | `POST` | Interactive What-If Scenario Simulator |
| `/api/chat` | `POST` | Interactive query to the FinFortify AI CFO Agent |
| `/api/nist-audit` | `GET` | NIST AI RMF 1.0 audit checklist and governance logs |
| `/api/system/status` | `GET` | System status, AI mode (`offline` / `llm`), version |
| `/api/system/health` | `GET` | Extended health check including LLM cache statistics |

---

## Verification & Testing

```powershell
# Python test suite (ETL, ML Forecast, What-If, API, Security, Cache, Token Harness)
.\.venv\Scripts\python.exe -m pytest tests -q

# Frontend XSS & CSP security checks
node --test tests/frontend_security.cjs
```

For Python 3.13.14, [requirements-local.lock](requirements-local.lock) records the audited exact package versions, while [requirements.txt](requirements.txt) defines minimum compatible versions for Python 3.10+.

---

## Repository Structure

```
FinFortify-AI/
├── app/
│   ├── main.py                  <- FastAPI app, security headers, static serving
│   ├── security.py              <- Chunked request size guard
│   ├── llm_client.py            <- Provider-agnostic LLM client + SQLite cache + offline heuristics
│   ├── ai_agent/analyst.py      <- KPI calculation, risk advisory, CFO Q&A, NIST checklist
│   ├── database/db_manager.py   <- SQLite connection, schema init, synthetic seed, audit logging
│   ├── database/schema.sql      <- Tables: transactions, forecasts, audit_logs, llm_cache
│   ├── etl/ingestor.py          <- CSV validation, deduplication, anomaly detection
│   └── forecasting/model.py     <- Ridge Regression forecasting & What-If simulator
├── data/examples/               <- Synthetic SME sample dataset
├── docs/                        <- Architecture documentation & diagrams
├── frontend/                    <- Stripe-inspired FinFortify AI dashboard (HTML/CSS/JS + local Chart.js)
├── tests/                       <- pytest & Node.js security test suites
├── .env.example                 <- Safe placeholder-only environment template
├── LICENSE                      <- MIT License (Copyright (c) 2026 AFILD preserved)
├── README.md                    <- Project overview
├── SETUP.bat                    <- Automated Windows virtual environment & dependency setup
├── START.bat                    <- Windows single-click application launcher
├── SETUP_GUIDE.md               <- Complete Windows portable setup guide
├── requirements.txt             <- Minimum dependency specifications (Python 3.10+)
├── requirements-local.lock      <- Audited exact lock file (Python 3.13.14)
└── run.py                       <- Local-only server launcher (127.0.0.1)
```

---

## License & Attribution

MIT License — see [LICENSE](LICENSE) for full terms. Original AFIS framework copyright (`Copyright (c) 2026 AFILD`) and Chart.js MIT license (`frontend/vendor/Chart.js.LICENSE.md`) are preserved in full.
