from fastapi.testclient import TestClient


def test_protection_endpoints_are_validated_and_return_results():
    from app.main import app

    client = TestClient(app)
    gap = client.post("/api/protection/insurance-gap", json={
        "business_type": "Synthetic retailer",
        "asset_value": 100000,
        "inventory_value": 250000,
        "equipment_value": 75000,
        "monthly_operating_expenses": 25000,
        "employee_count": 8,
        "interruption_months": 3,
        "coverages": {"property": 200000},
    })
    assert gap.status_code == 200
    assert gap.json()["summary"]["total_uncovered_exposure"] > 0

    score = client.post("/api/protection/score", json={
        "gap_percent": 40,
        "runway_months": 6,
        "cash_reserve": 30000,
        "monthly_expenses": 10000,
    })
    assert score.status_code == 200
    assert 0 <= score.json()["score"] <= 100

    crisis = client.post("/api/protection/crisis", json={
        "revenue_drop_percent": 30,
        "expense_increase_percent": 10,
        "recovery_months": 6,
    })
    assert crisis.status_code == 200
    assert len(crisis.json()["impact"]["timeline"]) == 6


def test_protection_endpoint_rejects_invalid_values():
    from app.main import app

    response = TestClient(app).post("/api/protection/score", json={
        "gap_percent": 120,
        "cash_reserve": 1,
        "monthly_expenses": 1,
    })
    assert response.status_code == 422
