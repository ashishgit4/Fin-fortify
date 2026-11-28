# Local chart dependency

- Chart.js version: 4.6.2 (UMD minified distribution).
- Download source: https://cdn.jsdelivr.net/npm/chart.js@4.6.2/dist/chart.umd.min.js
- Upstream release: https://github.com/chartjs/Chart.js/releases/tag/v4.6.2
- License: [MIT](Chart.js.LICENSE.md), retained from the same package version.
- SHA-256: `3f288f4f26882c26b58931fb586a9b4f30370b5de38d69dc005b0bd05b08e113`.
- OSV query for npm `chart.js` 4.6.2 returned no advisories during this review.

The application serves this file locally; it does not fetch the CDN at runtime.
No source maps are bundled. Fonts use system fallbacks; external icon fonts were
removed to avoid third-party browser requests.
