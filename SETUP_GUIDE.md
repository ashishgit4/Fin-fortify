# FinFortify AI — Windows Portable Setup Guide

**Protect. Predict. Prosper.**  
*Open-source financial intelligence platform built on the AFIS (MIT) architecture.*

---

## 1. Supported Python Version

- **Required:** Python **3.10+**
- **Verified Environment:** Python **3.13.14** on Windows 10 / 11

> **Note:** FinFortify AI runs **100% locally in offline mode** using synthetic SME financial data (`afis_finance.db` / `data/examples/sample_sme_transactions.csv`). No paid APIs, external databases, or cloud credentials are required.

---

## 2. Quick Start on Another Windows Laptop

### Option A: One-Click Batch Scripts (Recommended)

1. Copy the project folder (or clone `https://github.com/ashishgit4/FinFortify-AI.git`) to any location on your Windows laptop.
   > Do **not** copy `.venv/`, `.env`, or any personal `*.db` files from another machine—`SETUP.bat` creates a clean virtual environment automatically.
2. Double-click **`SETUP.bat`** (or run `.\SETUP.bat` in PowerShell / Command Prompt).
   - Verifies Python 3.10+ is installed
   - Creates a local `.venv` folder using relative paths
   - Upgrades `pip` and installs all dependencies from `requirements.txt`
   - Verifies all core imports (`fastapi`, `uvicorn`, `pandas`, `numpy`, `scikit-learn`, `httpx`, `pytest`)
   - Stops immediately with a clear `[ERROR]` message if any step fails
3. Double-click **`START.bat`** (or run `.\START.bat`).
4. Open your browser to:
   - `http://127.0.0.1:8000/static/index.html` (or `http://localhost:8000/`)

---

## 3. Manual Setup (PowerShell / Command Prompt)

If you prefer setting up the environment manually:

```powershell
# 1. Clone or navigate into the project directory
git clone https://github.com/ashishgit4/FinFortify-AI.git
cd FinFortify-AI

# 2. Create a fresh Python virtual environment
python -m venv .venv

# 3. Activate the virtual environment (PowerShell)
.\.venv\Scripts\Activate.ps1
# Or in Command Prompt (cmd.exe):
# .\.venv\Scripts\activate.bat

# 4. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 5. Start the application
python run.py
```

### Reproducible Lock File Install (Python 3.13)

To install the exact verified package versions recorded in `requirements-local.lock`:

```powershell
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-local.lock
```

---

## 4. Environment Variables (Optional)

FinFortify AI works immediately with **no `.env` file** and **no API keys**.  
If you want to customize optional settings, copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Available placeholders in `.env.example`:

- `ANTHROPIC_API_KEY`: Optional placeholder (offline heuristic mode is active by default; local verification build keeps external AI disabled)
- `PORT`: Local HTTP port (default: `8000`)
- `AFIS_DATABASE_PATH`: Relative path to the SQLite database file (default: `afis_finance.db`)

---

## 5. Running the Automated Test Suite

Run both the Python backend/ML/security suite and the Node.js frontend security tests:

```powershell
# Backend, ETL, ML Forecast, What-If, LLM Cache & Security tests
.\.venv\Scripts\python.exe -m pytest tests -v

# Frontend XSS & local-asset security tests (requires Node.js)
node --test tests/frontend_security.cjs
```

---

## 6. Troubleshooting on Windows

| Issue | Resolution |
|---|---|
| `Python 3.10 or higher was not found` | Install Python 3.10–3.13 from [python.org](https://www.python.org/downloads/) and check **"Add python.exe to PATH"**. |
| Windows opens the Microsoft Store when typing `python` | Disable the `python.exe` App Execution Alias in **Settings -> Apps -> Advanced app settings -> App execution aliases**, or install Python from python.org / Microsoft Store Python 3.13. |
| PowerShell blocks `Activate.ps1` | Use `START.bat` or run `.\.venv\Scripts\python.exe run.py` directly without activating, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. |
| Port `8000` is already in use | Set `$env:PORT = "8080"` before running `START.bat` or `.\.venv\Scripts\python.exe run.py`. |
| Moving the folder to another path or drive | Delete `.venv` and re-run `SETUP.bat` because Python virtual environments bind launcher paths to their creation directory. |
