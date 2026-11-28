"""Shared fixtures for the AFIS test suite."""
import pytest
import pandas as pd
from pathlib import Path
import os
import socket
import tempfile
import sqlite3
import threading

# Set the database before collection imports app.main (which initializes it).
_test_directory = tempfile.TemporaryDirectory(prefix="afis-tests-")
_previous_db = os.environ.get("AFIS_DATABASE_PATH")
os.environ["AFIS_DATABASE_PATH"] = str(Path(_test_directory.name) / "collection.db")
_network_guard = pytest.MonkeyPatch()
_pair_state = threading.local()
_original_connect = socket.socket.connect
_original_pair = socket.socketpair


def _deny_network(*args, **kwargs):
    raise RuntimeError("Network access is forbidden in AFIS tests.")


def _guard_connect(sock, address):
    # Windows implements socketpair via a private loopback pair for asyncio's
    # wakeup pipe. Permit only that scoped internal connection, not HTTP calls.
    if getattr(_pair_state, "active", False) and address[0] in {"127.0.0.1", "::1"}:
        return _original_connect(sock, address)
    return _deny_network()


def _local_socketpair(*args, **kwargs):
    _pair_state.active = True
    try:
        return _original_pair(*args, **kwargs)
    finally:
        _pair_state.active = False


_network_guard.setattr(socket, "socketpair", _local_socketpair)
_network_guard.setattr(socket.socket, "connect", _guard_connect)
_network_guard.setattr(socket.socket, "connect_ex", _deny_network)
_network_guard.setattr(socket, "create_connection", _deny_network)

# TestClient is in-process; no listening server is created.
from fastapi.testclient import TestClient
_client_init = TestClient.__init__


def _local_client_init(self, *args, **kwargs):
    kwargs.setdefault("base_url", "http://127.0.0.1:8000")
    return _client_init(self, *args, **kwargs)


_network_guard.setattr(TestClient, "__init__", _local_client_init)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    from app.database import db_manager
    from app import llm_client
    database = str(tmp_path / "synthetic.db")
    monkeypatch.setattr(db_manager, "DATABASE_PATH", database)
    monkeypatch.setattr(llm_client, "_DB_PATH", database)
    monkeypatch.setattr(llm_client, "_client", None)
    monkeypatch.setattr(llm_client, "_mode", "offline")
    real_connect = sqlite3.connect

    def confined_connect(path, *args, **kwargs):
        if str(path) != ":memory:":
            resolved = Path(path).resolve()
            assert resolved.is_relative_to(tmp_path.resolve()), "Test database escaped its temporary directory"
        return real_connect(path, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", confined_connect)
    db_manager.init_db()
    yield


def pytest_unconfigure(config):
    _network_guard.undo()
    if _previous_db is None:
        os.environ.pop("AFIS_DATABASE_PATH", None)
    else:
        os.environ["AFIS_DATABASE_PATH"] = _previous_db
    _test_directory.cleanup()


SAMPLE_DATA_PATH = Path(__file__).parent.parent / "data" / "examples" / "sample_sme_transactions.csv"


@pytest.fixture
def sample_df():
    """Generate fixtures; never read a ledger file during tests."""
    return pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=24, freq="ME").strftime("%Y-%m-%d"),
        "transaction_id": [f"SYNTHETIC-{i}" for i in range(24)],
        "amount": [1000.0] * 24,
        "type": ["revenue", "expense"] * 12,
        "category": ["Synthetic"] * 24,
        "description": ["Generated test fixture"] * 24,
    })


@pytest.fixture
def minimal_df():
    """Minimal in-memory DataFrame for fast unit tests."""
    data = {
        "date": pd.date_range("2024-01-01", periods=24, freq="ME").strftime("%Y-%m-%d").tolist(),
        "transaction_id": [f"TXN-TEST-{i:03d}" for i in range(24)],
        "amount": [100000.0 + i * 1000 for i in range(12)] + [60000.0 + i * 500 for i in range(12)],
        "type": ["revenue"] * 12 + ["expense"] * 12,
        "category": ["product_sales"] * 12 + ["payroll"] * 12,
        "description": ["Monthly sales"] * 12 + ["Payroll"] * 12,
    }
    return pd.DataFrame(data)
