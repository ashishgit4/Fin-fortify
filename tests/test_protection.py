from app.protection import analyze_insurance_gap, calculate_protection_score, simulate_crisis


def test_insurance_gap_exposes_uncovered_property():
    result = analyze_insurance_gap(
        business_type="Electronics retailer",
        asset_value=1_000_000,
        inventory_value=200_000,
        equipment_value=100_000,
        monthly_operating_expenses=50_000,
        employee_count=4,
        interruption_months=3,
        coverages={"property": 400_000},
    )
    property_risk = next(item for item in result["risks"] if item["key"] == "property")
    assert property_risk["uncovered_exposure"] == 900_000
    assert property_risk["gap_percent"] == 75.0
    assert result["summary"]["total_uncovered_exposure"] > 0


def test_protection_score_is_bounded_and_explains_components():
    result = calculate_protection_score(
        gap_percent=40,
        runway_months=6,
        cash_reserve=30_000,
        monthly_expenses=10_000,
    )
    assert 0 <= result["score"] <= 100
    assert set(result["components"]) == {"coverage", "cash_reserve", "runway"}


def test_crisis_simulation_reports_cash_impact():
    result = simulate_crisis(
        monthly_income=10_000,
        monthly_expenses=6_000,
        current_cash=50_000,
        revenue_drop_percent=50,
        expense_increase_percent=10,
        recovery_months=3,
    )
    assert result["stressed"]["monthly_net"] == -1_600
    assert len(result["impact"]["timeline"]) == 3
    assert result["impact"]["cash_difference_at_recovery"] < 0
