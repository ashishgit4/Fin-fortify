"""Security checks run in-process against generated, disposable data only."""
import asyncio
import socket
import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import db_manager
from app.etl.ingestor import ETLIngestor
from app.security import RequestSizeLimit


@pytest.mark.parametrize("headers", [
    {"Origin": "https://untrusted.example"},
    {"Origin": "null"},
    {"Sec-Fetch-Site": "cross-site"},
])
def test_cross_origin_rejected(headers):
    assert TestClient(app).get("/api/transactions", headers=headers).status_code == 403


@pytest.mark.parametrize("path", ["/", "/static/index.html"])
@pytest.mark.parametrize("method", ["get", "head"])
def test_shared_link_top_level_navigation_allowed(path, method):
    response = getattr(TestClient(app), method)(path, headers={
        "Origin": "https://mail.example",
        "Sec-Fetch-Site": "cross-site",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "document",
    })
    assert response.status_code == 200


def test_direct_homepage_navigation_allowed():
    assert TestClient(app).get("/").status_code == 200


def test_shared_link_api_request_still_rejected():
    response = TestClient(app).get("/api/transactions", headers={
        "Origin": "https://mail.example",
        "Sec-Fetch-Site": "cross-site",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "document",
    })
    assert response.status_code == 403


def test_untrusted_host_rejected():
    assert TestClient(app).get("/api/kpis", headers={"Host": "untrusted.example"}).status_code == 400


def test_headers_and_local_assets():
    response = TestClient(app).get("/static/index.html")
    assert response.status_code == 200
    assert "script-src 'self';" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-store"
    assert 'src="https://' not in response.text and 'href="https://' not in response.text
    assert "onclick=" not in response.text and "onkeydown=" not in response.text
    assert TestClient(app).get("/static/vendor/chart.umd.min.js").status_code == 200


def test_external_ai_disabled_even_with_key(monkeypatch):
    from app import llm_client
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-not-a-secret")
    llm_client._init_client()
    assert llm_client.get_mode() == "offline"
    assert llm_client._client is None
    assert "summary" in llm_client.generate_financial_narrative({"runway": 5})


def test_network_blocked():
    with pytest.raises(RuntimeError, match="Network access"):
        socket.create_connection(("example.invalid", 443))


def test_database_confined(tmp_path):
    assert Path(db_manager.DATABASE_PATH).is_relative_to(tmp_path)
    with pytest.raises(AssertionError, match="escaped"):
        sqlite3.connect(Path(__file__).parents[1] / "must-not-create.db")


def test_logs_never_store_input():
    marker = "SYNTHETIC_PRIVATE_MARKER"
    db_manager.log_audit("WARNING", "ETL", marker, marker)
    ETLIngestor.ingest_csv(f"Date,Type,Amount,Category,Description\ninvalid,income,55,{marker},{marker}")
    with db_manager.get_db_connection() as conn:
        rows = conn.execute("SELECT message, details FROM audit_logs").fetchall()
    assert marker not in str([tuple(row) for row in rows])


@pytest.mark.parametrize("amount", ["nan", "inf", "-inf", "-1", "1e300"])
def test_invalid_amount_rejected(amount):
    result = ETLIngestor.ingest_csv(f"Date,Type,Amount,Category,Description\n2026-06-01,income,{amount},Synthetic,Test")
    assert result["rejected"] == 1


def test_calendar_validation():
    assert not ETLIngestor.validate_date("2026-02-30")
    assert ETLIngestor.validate_date("2024-02-29")


def test_missing_header_rejected():
    with pytest.raises(ValueError):
        ETLIngestor.ingest_csv("date,amount\n2026-06-01,10")


def test_batch_rolls_back_after_mid_import_failure():
    with db_manager.get_db_connection() as conn:
        before = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    # First row inserted, second row warns, third row fails: no partial commit.
    original = ETLIngestor.check_duplicate
    calls = 0
    def fail_later(*args):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("synthetic failure")
        return original(*args)
    with patch.object(ETLIngestor, "check_duplicate", side_effect=fail_later):
        with pytest.raises(RuntimeError):
            ETLIngestor.ingest_csv("Date,Type,Amount,Category,Description\n2026-06-01,income,10,Synthetic,Test\ninvalid,income,10,Synthetic,Test\n2026-06-02,income,10,Synthetic,Test")
    with db_manager.get_db_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == before


def test_error_does_not_disclose_exception():
    with patch("app.main.AIFinancialAnalyst.calculate_kpis", side_effect=RuntimeError("SYNTHETIC_PRIVATE_MARKER")):
        response = TestClient(app).get("/api/kpis")
    assert response.status_code == 500
    assert "SYNTHETIC_PRIVATE_MARKER" not in response.text


def test_upload_over_old_limit_accepted():
    from app.security import MAX_CSV_BYTES, MAX_UPLOAD_REQUEST_BYTES
    from unittest.mock import patch
    assert MAX_CSV_BYTES == 100_000_000
    assert MAX_UPLOAD_REQUEST_BYTES > MAX_CSV_BYTES
    with patch.object(ETLIngestor, "ingest_csv_stream", return_value={"processed": 1, "inserted": 1, "duplicates": 0}) as parser, patch("app.main.CashFlowForecaster.train_and_forecast", return_value=[]):
        response = TestClient(app).post("/api/ingest", files={"file": ("test.csv", b"x" * 2_000_001)})
        assert response.status_code == 200
        parser.assert_called_once()


def test_file_over_100_mb_rejected_without_reading():
    from app.main import ingest_csv
    from app.security import MAX_CSV_BYTES
    from fastapi import HTTPException

    class OversizedFile:
        def seek(self, *_args):
            pass

        def tell(self):
            return MAX_CSV_BYTES + 1

    class Upload:
        file = OversizedFile()

        async def close(self):
            pass

    with pytest.raises(HTTPException) as exc:
        asyncio.run(ingest_csv(Upload()))
    assert exc.value.status_code == 413


def test_chunked_limit_before_parser():
    async def check():
        messages = iter([
            {"type": "http.request", "body": b"123", "more_body": True},
            {"type": "http.request", "body": b"456", "more_body": False},
        ])
        sent = []
        async def receive():
            return next(messages)
        async def send(message):
            sent.append(message)
        async def forbidden(*args):
            raise AssertionError("Oversized body reached parser")
        await RequestSizeLimit(forbidden, max_bytes=5)({"type": "http", "method": "POST"}, receive, send)
        assert sent[0]["status"] == 413
    asyncio.run(check())


@pytest.mark.parametrize("delta", ["NaN", "Infinity", -101, 1001])
def test_unbounded_scenario_rejected(delta):
    assert TestClient(app).post("/api/forecast/whatif", json={"income_delta_pct": delta}).status_code == 422


def test_synthetic_ingest_and_forecast_smoke():
    response = TestClient(app).post("/api/ingest", files={"file": ("synthetic.csv", b"Date,Type,Amount,Category,Description\n2026-06-01,income,120,Synthetic,Generated")})
    assert response.status_code == 200
    assert response.json()["summary"]["inserted"] == 1
    assert len(TestClient(app).get("/api/forecast").json()) == 12
    assert len(TestClient(app).post("/api/forecast/whatif", json={"income_delta_pct": -20}).json()["scenario"]) == 12


def test_launcher_is_local_and_does_not_read_env():
    source = (Path(__file__).parents[1] / "run.py").read_text()
    assert 'host="127.0.0.1"' in source
    assert 'reload=False' in source
    assert 'open(env_file)' not in source
