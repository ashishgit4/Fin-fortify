import os
import sys


def check_dependencies():
    """Verify core runtime dependencies before starting the local server."""
    try:
        import fastapi  # noqa: F401
        import uvicorn  # noqa: F401
        import pandas  # noqa: F401
        import sklearn  # noqa: F401
    except ImportError as exc:
        print(f"Error: Missing dependencies! ({exc.name})")
        print("Please run SETUP.bat or: pip install -r requirements.txt")
        sys.exit(1)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    check_dependencies()

    try:
        port = int(os.environ.get("PORT", "8000"))
    except ValueError:
        port = 8000

    print("==========================================================")
    print("         FinFortify AI — Protect. Predict. Prosper.       ")
    print("       (MIT Open-Source · Built on AFIS Architecture)     ")
    print("==========================================================")
    print(" * Database:  SQLite (relative path: afis_finance.db)")
    print(" * Ingestion: ETL pipeline with NIST RMF verification")
    print(" * AI Agent:  FinFortify AI CFO + NIST Governance Trail")
    print(" * ML Model:  Cash Flow Ridge Time-Series Forecasting")
    print("----------------------------------------------------------")
    print(f" => Dashboard URL: http://127.0.0.1:{port}/static/index.html")
    print(f" => Localhost URL: http://localhost:{port}/")
    print("==========================================================")

    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=False, access_log=False)
