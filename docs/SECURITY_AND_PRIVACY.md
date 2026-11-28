# Security and Privacy

- Financial records stay in local SQLite by default.
- The CFO defaults to offline heuristics and needs no API key.
- Requests are limited, CORS is restricted to local origins, and CSP, `nosniff`, and `no-referrer` headers are enabled.
- CSV input is size-limited, schema-validated, deduplicated, and audited.
- Frontend API text is escaped before rendering.
- Protection results are illustrative planning estimates, not financial, legal, or insurance advice.

Render uses ephemeral `/tmp` storage in the included preparation manifest. Add reviewed persistent storage before production use; never commit databases or secrets.
