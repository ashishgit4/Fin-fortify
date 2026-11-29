import os
import csv
from urllib.parse import urlsplit
from typing import Annotated
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.database.db_manager import init_db, get_db_connection, log_audit
from app.etl.ingestor import ETLIngestor
from app.forecasting.model import CashFlowForecaster
from app.ai_agent.analyst import AIFinancialAnalyst
from app.security import MAX_CSV_BYTES, MAX_POST_BYTES, MAX_UPLOAD_REQUEST_BYTES, RequestSizeLimit
from app.protection import analyze_insurance_gap, calculate_protection_score, simulate_crisis

app = FastAPI(title="FinFortify AI — Financial Intelligence API", version="1.0.0")

# Enable CORS for local testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_origin_regex=r"https?://(127\.0\.0\.1|localhost)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
allowed_hosts = ["127.0.0.1", "localhost"]
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    allowed_hosts.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)
app.add_middleware(RequestSizeLimit)


@app.middleware("http")
async def local_browser_guard(request: Request, call_next):
    origin = request.headers.get("origin")
    parsed = urlsplit(origin or "")
    deployment_origin = "https://" + os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
    local_origin = origin is None or (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"} and not parsed.username) or origin == deployment_origin
    # Browsers may attach an Origin header when a link is opened from another
    # site (mail/chat apps, private browsing, mobile browsers). Only relax the
    # guard for document navigations to these public HTML entry points.
    public_navigation = (
        request.method in {"GET", "HEAD"}
        and request.url.path in {"/", "/static/index.html"}
        and request.headers.get("sec-fetch-mode") == "navigate"
        and request.headers.get("sec-fetch-dest") == "document"
    )
    if not local_origin and not public_navigation:
        return JSONResponse({"detail": "Origin not allowed."}, status_code=403)
    if request.method == "POST":
        if request.url.path == "/api/ingest" and os.environ.get("AFIS_PUBLIC_DEMO", "").lower() == "true":
            return JSONResponse({"detail": "Public demo uses built-in synthetic data only. Uploads require local mode."}, status_code=403)
        try:
            limit = MAX_UPLOAD_REQUEST_BYTES if request.url.path == "/api/ingest" else MAX_POST_BYTES
            if int(request.headers.get("content-length", "0")) > limit:
                return JSONResponse({"detail": "Request too large."}, status_code=413)
        except ValueError:
            return JSONResponse({"detail": "Invalid content length."}, status_code=400)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response

# Initialize SQLite database and tables
init_db()

# Request model for chat endpoint
class ChatRequest(BaseModel):
    message: str = Field(max_length=2000)

# Request model for What-If scenario simulator
class WhatIfRequest(BaseModel):
    income_delta_pct: float = Field(default=0.0, ge=-100, le=1000, allow_inf_nan=False)
    expense_delta_pct: float = Field(default=0.0, ge=-100, le=1000, allow_inf_nan=False)


class InsuranceGapRequest(BaseModel):
    business_type: str = Field(default="Small business", max_length=100)
    asset_value: float = Field(default=0.0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    inventory_value: float = Field(default=0.0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    equipment_value: float = Field(default=0.0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    monthly_operating_expenses: float = Field(default=0.0, ge=0, le=100_000_000, allow_inf_nan=False)
    employee_count: int = Field(default=0, ge=0, le=1_000_000)
    interruption_months: int = Field(default=3, ge=1, le=24)
    coverages: dict[str, Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]] = Field(default_factory=dict)
    deductibles: dict[str, Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]] = Field(default_factory=dict)


class ProtectionScoreRequest(BaseModel):
    gap_percent: float = Field(ge=0, le=100, allow_inf_nan=False)
    runway_months: float | None = Field(default=None, ge=0, le=1_000_000, allow_inf_nan=False)
    cash_reserve: float = Field(allow_inf_nan=False)
    monthly_expenses: float = Field(ge=0, le=100_000_000, allow_inf_nan=False)


class CrisisRequest(BaseModel):
    revenue_drop_percent: float = Field(default=30.0, ge=0, le=100, allow_inf_nan=False)
    expense_increase_percent: float = Field(default=10.0, ge=0, le=1_000, allow_inf_nan=False)
    recovery_months: int = Field(default=6, ge=1, le=24)

@app.get("/api/kpis")
def get_kpis():
    """Retrieve financial performance indicators."""
    try:
        return AIFinancialAnalyst.calculate_kpis()
    except Exception as e:
        raise HTTPException(status_code=500, detail="Operation failed.")

@app.get("/api/transactions")
def get_transactions():
    """Retrieve list of historical transactions."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM transactions ORDER BY date DESC LIMIT 100")
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail="Operation failed.")


@app.get("/api/transactions/monthly")
def monthly_transactions():
    """Full ledger chart aggregates, independent of the recent-table limit."""
    return [{"date": row["month"] + "-01", "type": row["type"], "amount": row["total"]}
            for row in CashFlowForecaster.fetch_monthly_aggregates().to_dict("records")]

@app.post("/api/ingest")
async def ingest_csv(file: UploadFile = File(...)):
    """Upload CSV ledger file and trigger automated ETL pipeline."""
    try:
        if os.environ.get("AFIS_PUBLIC_DEMO", "").lower() == "true":
            raise HTTPException(status_code=403, detail="Public demo uses built-in synthetic data only. Uploads require local mode.")
        file.file.seek(0, 2)
        if file.file.tell() > MAX_CSV_BYTES:
            raise HTTPException(status_code=413, detail="CSV exceeds 100 MB limit.")
        file.file.seek(0)
        
        # Run ETL
        summary = await run_in_threadpool(ETLIngestor.ingest_csv_stream, file.file)
        if not summary["inserted"] and not summary["duplicates"]:
            raise HTTPException(status_code=400, detail="CSV contains no valid transactions. Use Date, Type (income/expense), Amount, Category and optional Description.")
        
        # Re-train forecasting model with new data
        try:
            await run_in_threadpool(CashFlowForecaster.train_and_forecast)
        except Exception:
            log_audit("ERROR", "ML_MODEL", "Retraining failed after ingestion.")
            return {"status": "success", "message": "Ledger saved; forecast refresh failed. Retry forecast separately.", "summary": summary, "forecast_updated": False}
        
        return {
            "status": "success",
            "message": "ETL ingestion and model retraining completed.",
            "summary": summary
        }
    except HTTPException:
        raise
    except (ValueError, UnicodeError, csv.Error):
        log_audit("WARNING", "ETL", "Invalid CSV.")
        raise HTTPException(status_code=400, detail="Invalid CSV input.")
    except Exception:
        log_audit("ERROR", "ETL", "Ingestion failed.")
        raise HTTPException(status_code=500, detail="Operation failed.")
    finally:
        await file.close()

@app.get("/api/forecast")
def get_forecast():
    """Trigger ML modeling and return 12-month projections."""
    try:
        forecasts = CashFlowForecaster.train_and_forecast()
        return forecasts
    except Exception as e:
        raise HTTPException(status_code=500, detail="Operation failed.")

@app.post("/api/forecast/whatif")
def get_whatif_forecast(payload: WhatIfRequest):
    """Epic 5: What-If Scenario Simulator. Applies revenue/expense deltas to base forecast."""
    try:
        results = CashFlowForecaster.whatif_forecast(
            income_delta_pct=payload.income_delta_pct,
            expense_delta_pct=payload.expense_delta_pct
        )
        return {"scenario": results, "income_delta_pct": payload.income_delta_pct, "expense_delta_pct": payload.expense_delta_pct}
    except Exception as e:
        raise HTTPException(status_code=500, detail="Operation failed.")


@app.post("/api/protection/insurance-gap")
def insurance_gap(payload: InsuranceGapRequest):
    """Calculate transparent, educational coverage-gap estimates."""
    try:
        return analyze_insurance_gap(**payload.model_dump())
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Invalid protection analysis input.")


@app.post("/api/protection/score")
def protection_score(payload: ProtectionScoreRequest):
    """Calculate a resilience score from coverage and liquidity inputs."""
    try:
        return calculate_protection_score(**payload.model_dump())
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Invalid protection score input.")


@app.post("/api/protection/crisis")
def crisis_simulation(payload: CrisisRequest):
    """Run a hypothetical revenue/expense stress scenario using current KPIs."""
    try:
        kpis = AIFinancialAnalyst.calculate_kpis()
        monthly_income = kpis["avg_monthly_income"]
        monthly_expenses = kpis["avg_monthly_expense"]
        return simulate_crisis(
            monthly_income=monthly_income,
            monthly_expenses=monthly_expenses,
            current_cash=kpis["current_cash"],
            **payload.model_dump(),
        )
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Invalid crisis simulation input.")

@app.post("/api/chat")
def chat_with_analyst(payload: ChatRequest):
    """Chat with the AI Financial Analyst virtual CFO."""
    try:
        response_text = AIFinancialAnalyst.answer_query(payload.message)
        return {"response": response_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail="Operation failed.")

@app.get("/api/nist-audit")
def get_nist_audit():
    """Retrieve the NIST AI RMF 1.0 audit parameters and metrics."""
    try:
        checklist = AIFinancialAnalyst.get_nist_rmf_checklist()
        
        # Fetch latest logs
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT 10")
        logs = cursor.fetchall()
        conn.close()
        
        return {
            "checklist": checklist,
            "recent_logs": [dict(log) for log in logs]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="Operation failed.")

@app.get("/api/system/status")
def system_status():
    """Returns the current system status, AI mode, and version."""
    from app.llm_client import get_mode
    return {
        "status": "running",
        "ai_mode": get_mode(),
        "version": "1.0.0"
    }

@app.get("/api/system/health")
def system_health():
    """Extended health check: returns AI mode, cache stats, and version."""
    from app.llm_client import get_mode
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM llm_cache")
        cache_total = cursor.fetchone()[0]
        cursor.execute(
            "SELECT COUNT(*) FROM llm_cache WHERE (julianday('now') - julianday(created_at)) * 86400 < 86400"
        )
        cache_active = cursor.fetchone()[0]
        cursor.execute("SELECT COALESCE(SUM(tokens_used), 0) FROM llm_cache")
        total_tokens = cursor.fetchone()[0]
        conn.close()
    except Exception:
        raise HTTPException(status_code=503, detail="Database health check failed.")

    return {
        "status": "running",
        "ai_mode": get_mode(),
        "version": "1.0.0",
        "llm_cache": {
            "total_entries": cache_total,
            "active_entries_24h": cache_active,
            "total_tokens_saved": total_tokens
        }
    }

# Root redirect to the local dashboard
@app.get("/", include_in_schema=False)
def root_redirect():
    return RedirectResponse(url="/static/index.html")


# Mount Frontend static files
frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")
else:
    # Fail-safe print for initialization
    print(f"Warning: Frontend directory not found at {frontend_path}")
