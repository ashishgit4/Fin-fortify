# Hackathon bug-fix checkpoint — 2026-11-29

- Cash = posted ledger income minus expenses; removed invented opening capital and expense defaults. INR amounts remain unchanged.
- Trailing three-calendar-month averages use UTC today, exclude future entries and handle one-sided ledgers. Net-burn runway is zero with no cash; otherwise no net burn is explicitly labelled.
- Crisis uses the same trailing averages. Insurance values are bounded/finite; negative ledger cash no longer breaks protection scoring. Frontend reports validation failures.
- Chart aggregates cover the full ledger, not only the latest 100 rows. Forecast months are calendar-exact and missing historical months are zero-filled.
- Upload cap remains 100,000,000 bytes with disk-spooled requests, bounded CSV lines and streaming parsing. Revenue aliases work. Invalid-only uploads fail clearly. Committed uploads report forecast failures separately.
- Render same-origin HTTPS is allowed; public demo rejects uploads before body processing and uses built-in synthetic data. Health checks fail on database errors.
- Verified: 88 Python tests, 6 frontend tests, production Vite build; real HTTP upload of 52,429,521 bytes / 27,499 synthetic rows in disposable local DB, exact cash delta ₹274,990.
- Browser: dashboard, insurance/score, crisis 30/10/6, invalid crisis input, what-if, AI CFO and audit navigation passed; no observed JS/network errors.
- Local server restored at http://127.0.0.1:8767/static/index.html. No push or deployment performed. Hosted infrastructure limits remain unverified until deployment; uploads intentionally local-only in public mode.

Recheck: `.venv/Scripts/python.exe -m pytest tests -q`; `node --test tests/frontend_security.cjs`; `.venv/Scripts/python.exe tests/verify_large_upload.py`; `npm run build` in `frontend/ui`.
