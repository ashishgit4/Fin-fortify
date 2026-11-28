# API Reference

All endpoints are local-first and use synthetic or user-supplied ledger data. Protection outputs are educational estimates, not insurance quotes or financial advice.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/kpis` | Current ledger KPIs |
| GET | `/api/forecast` | Twelve-month cash-flow projection |
| POST | `/api/forecast/whatif` | Revenue/expense scenario |
| POST | `/api/protection/insurance-gap` | Coverage-gap analysis |
| POST | `/api/protection/score` | Coverage/liquidity resilience score |
| POST | `/api/protection/crisis` | Hypothetical financial stress test |
| POST | `/api/chat` | Offline CFO response |
| POST | `/api/ingest` | Validate and import CSV ledger |

Protection request bounds and defaults are defined in `app/main.py`. POST requests are size-limited and ledger data is not sent to external services.
