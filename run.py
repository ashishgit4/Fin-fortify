import os
import sys
import argparse
import json
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError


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


def server_ready(port):
    try:
        with urlopen(f"http://127.0.0.1:{port}/openapi.json", timeout=1) as response:
            return json.load(response).get("info", {}).get("title", "").startswith("FinFortify AI")
    except (URLError, OSError, ValueError):
        return False


def start_background(port):
    """Run independently of this terminal or an agent tool session."""
    if server_ready(port):
        print(f"FinFortify AI is already running on port {port}.")
        return
    root = Path(__file__).resolve().parent
    log_path = root / '.temp' / 'server.log'
    log_path.parent.mkdir(exist_ok=True)
    options = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {"start_new_session": True}
    with log_path.open('ab') as log:
        process = subprocess.Popen(
            [sys.executable, str(root / 'run.py'), '--port', str(port)],
            cwd=root, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            env={**os.environ, 'PYTHONIOENCODING': 'utf-8'}, **options)
    for _ in range(60):
        if process.poll() is not None:
            raise RuntimeError(f"Server exited. See {log_path}")
        if server_ready(port):
            print(f"Background server started (PID {process.pid}). Log: {log_path}")
            return
        time.sleep(.25)
    process.terminate()
    process.wait(timeout=10)
    raise RuntimeError(f"Server startup timed out. See {log_path}")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    check_dependencies()

    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=os.environ.get('PORT', '8000'))
    parser.add_argument('--background', action='store_true')
    parser.add_argument('--open-browser', action='store_true')
    args = parser.parse_args()
    port = args.port
    if not 1 <= port <= 65535:
        parser.error('Port must be between 1 and 65535.')
    if args.background:
        try:
            start_background(port)
        except RuntimeError as error:
            print(str(error), file=sys.stderr)
            sys.exit(1)
        url = f'http://127.0.0.1:{port}/static/index.html'
        print(url)
        if args.open_browser:
            import webbrowser
            webbrowser.open(url)
        sys.exit(0)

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
