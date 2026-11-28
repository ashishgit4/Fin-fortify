from contextlib import closing
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database.db_manager import get_db_connection
from app.ai_agent.analyst import AIFinancialAnalyst


def ledger(rows):
    with closing(get_db_connection()) as conn, conn:
        conn.execute('DELETE FROM transactions')
        for date, kind, amount in rows:
            conn.execute("INSERT INTO transactions(date,type,amount,category) VALUES(date('now',?),?,?, 'Synthetic')", (date, kind, amount))


def test_ledger_cash_margin_and_trailing_average():
    ledger([('-1 month', 'income', 900), ('-1 month', 'expense', 300),
            ('-1 year', 'income', 100), ('+1 month', 'income', 99999)])
    k = AIFinancialAnalyst.calculate_kpis()
    assert k['current_cash'] == k['net_profit'] == 700
    assert k['net_margin_percent'] == 70
    assert k['net_cash_flow_3m'] == 200
    assert k['avg_monthly_income'] == 300
    assert k['avg_monthly_expense'] == 100
    assert k['runway'] == 'No net burn'


def test_expense_only_and_empty_ledger():
    ledger([('-1 month', 'expense', 300)])
    k = AIFinancialAnalyst.calculate_kpis()
    assert k['current_cash'] == -300
    assert k['net_cash_flow_3m'] == -100
    assert k['runway'] == 0
    ledger([])
    k = AIFinancialAnalyst.calculate_kpis()
    assert k['current_cash'] == k['avg_monthly_expense'] == 0


def test_crisis_exact_30_10_6():
    ledger([('-1 month', 'income', 9000), ('-1 month', 'expense', 3000)])
    r = TestClient(app).post('/api/protection/crisis', json=dict(revenue_drop_percent=30, expense_increase_percent=10, recovery_months=6))
    assert r.status_code == 200
    assert r.json()['stressed']['monthly_net'] == 1000
    assert r.json()['impact']['cash_difference_at_recovery'] == -6000


@pytest.mark.parametrize('value', [-1, 1e300, 'NaN'])
def test_invalid_coverage_values(value):
    assert TestClient(app).post('/api/protection/insurance-gap', json={'coverages': {'property': value}}).status_code == 422


def test_negative_cash_protection_score():
    r = TestClient(app).post('/api/protection/score', json=dict(gap_percent=50, cash_reserve=-500, monthly_expenses=100))
    assert r.status_code == 200
    assert r.json()['components']['cash_reserve'] == 0


def test_demo_blocks_uploads(monkeypatch):
    monkeypatch.setenv('AFIS_PUBLIC_DEMO', 'true')
    assert TestClient(app).post('/api/ingest', files={'file': ('test.csv', b'anything')}).status_code == 403


def test_deployment_origin_and_spoofing(monkeypatch):
    monkeypatch.setenv('RENDER_EXTERNAL_HOSTNAME', 'finfortify.onrender.com')
    client = TestClient(app)
    assert client.post('/api/protection/crisis', json={}, headers={'Origin': 'https://finfortify.onrender.com'}).status_code == 200
    assert client.post('/api/protection/crisis', json={}, headers={'Origin': 'http://localhost:80@evil.example'}).status_code == 403


def test_csv_errors_and_revenue_alias():
    client = TestClient(app)
    for body in [b'Date,Type,Amount,Category\ninvalid,income,1,Test', b'x'*65537]:
        assert client.post('/api/ingest', files={'file': ('bad.csv', body)}).status_code == 400
    body = b'Date,Type,Amount,Category\n2026-01-01,revenue,123.45,SyntheticAlias'
    r = client.post('/api/ingest', files={'file': ('ok.csv', body)})
    assert r.status_code == 200
    assert r.json()['summary']['inserted'] == 1


def test_chart_uses_all_transactions_not_recent_limit():
    ledger([('-1 month', 'income', 10)] * 120)
    client = TestClient(app)
    assert len(client.get('/api/transactions').json()) == 100
    assert sum(r['amount'] for r in client.get('/api/transactions/monthly').json()) == 1200


def test_forecast_months_include_gaps_and_exclude_future():
    from app.forecasting.model import CashFlowForecaster
    ledger([('-6 month', 'income', 100), ('-1 month', 'expense', 20), ('+2 year', 'income', 90000)])
    forecasts = CashFlowForecaster.train_and_forecast()
    import pandas as pd
    periods = pd.PeriodIndex([row['month'] for row in forecasts], freq='M')
    assert len(periods) == 12
    assert all(periods[i] + 1 == periods[i+1] for i in range(11))
    assert max(row['income'] for row in forecasts) < 90000
