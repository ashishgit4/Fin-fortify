"""Local, educational business-protection calculations.

These calculations are deliberately deterministic and conservative. They are
planning estimates, not insurance quotes, underwriting decisions, or legal
advice. Every result includes the assumptions used so the UI can explain it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RiskDefinition:
    key: str
    label: str
    severity: str
    explanation: str


RISK_DEFINITIONS = (
    RiskDefinition("property", "Property damage", "high", "Business assets, inventory, and equipment could be damaged or lost."),
    RiskDefinition("fire", "Fire-related loss", "critical", "Fire can affect physical assets and temporarily interrupt operations."),
    RiskDefinition("equipment", "Equipment breakdown", "medium", "A critical equipment failure can require replacement and downtime."),
    RiskDefinition("cyber", "Cyber incident", "high", "Recovery, notification, and interruption costs can follow a cyber event."),
    RiskDefinition("business_interruption", "Business interruption", "high", "Fixed operating costs continue while revenue is disrupted."),
    RiskDefinition("liability", "General liability", "medium", "A claim can create legal, settlement, and defense costs."),
    RiskDefinition("employee", "Employee-related risk", "medium", "A small team can create continuity and replacement-cost exposure."),
)


def _money(value: float) -> float:
    return round(max(0.0, float(value)), 2)


def _amount(value: float) -> float:
    """Round a financial amount while preserving a negative stress result."""
    return round(float(value), 2)


def _coverage(coverages: dict[str, float], key: str) -> float:
    return _money(coverages.get(key, 0.0))


def analyze_insurance_gap(
    *,
    business_type: str,
    asset_value: float,
    inventory_value: float,
    equipment_value: float,
    monthly_operating_expenses: float,
    employee_count: int,
    interruption_months: int,
    coverages: dict[str, float] | None = None,
    deductibles: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Return transparent exposure, coverage, and gap estimates."""
    coverages = coverages or {}
    deductibles = deductibles or {}
    assets = _money(asset_value)
    inventory = _money(inventory_value)
    equipment = _money(equipment_value)
    monthly_expenses = _money(monthly_operating_expenses)
    employees = max(0, int(employee_count))
    months = max(1, min(24, int(interruption_months)))
    physical_assets = assets + inventory + equipment

    # Assumptions are intentionally simple and visible. They prevent the
    # analyzer from presenting a fabricated insurer payout as a prediction.
    exposures = {
        "property": physical_assets,
        "fire": physical_assets,
        "equipment": equipment,
        "cyber": monthly_expenses * 2.0 + employees * 1000.0,
        "business_interruption": monthly_expenses * months,
        "liability": monthly_expenses * 3.0 + employees * 2500.0,
        "employee": employees * max(monthly_expenses / max(employees, 1), 0.0) * 2.0,
    }

    risks = []
    for definition in RISK_DEFINITIONS:
        exposure = _money(exposures[definition.key])
        entered = _coverage(coverages, definition.key)
        deductible = min(exposure, _coverage(deductibles, definition.key))
        eligible = max(0.0, entered - deductible)
        uncovered = max(0.0, exposure - eligible)
        gap_pct = round((uncovered / exposure) * 100.0, 1) if exposure else 0.0
        if gap_pct >= 75:
            severity = "critical" if definition.severity == "critical" else "high"
        elif gap_pct >= 40:
            severity = "high"
        elif gap_pct > 0:
            severity = "medium"
        else:
            severity = "low"
        risks.append({
            "key": definition.key,
            "label": definition.label,
            "severity": severity,
            "exposure": exposure,
            "entered_coverage": entered,
            "deductible": deductible,
            "eligible_coverage": _money(eligible),
            "uncovered_exposure": _money(uncovered),
            "gap_percent": gap_pct,
            "explanation": definition.explanation,
            "professional_questions": [
                f"What exclusions apply to {definition.label.lower()}?",
                "How are deductibles and limits applied to a real claim?",
            ],
        })

    total_exposure = _money(sum(item["exposure"] for item in risks))
    total_uncovered = _money(sum(item["uncovered_exposure"] for item in risks))
    weighted_gap = round((total_uncovered / total_exposure) * 100.0, 1) if total_exposure else 0.0
    priority_actions = [
        f"Review {item['label']} first: estimated gap is {item['gap_percent']:.1f}%."
        for item in sorted(risks, key=lambda item: item["uncovered_exposure"], reverse=True)[:3]
        if item["uncovered_exposure"] > 0
    ]
    return {
        "business_type": business_type.strip() or "Small business",
        "assumptions": {
            "interruption_months": months,
            "cyber_formula": "2 months of operating expenses + ₹1,000 per employee",
            "liability_formula": "3 months of operating expenses + ₹2,500 per employee",
            "disclaimer": "Illustrative planning estimate; not a guaranteed insurance payout or professional advice.",
        },
        "risks": risks,
        "summary": {
            "total_exposure": total_exposure,
            "total_uncovered_exposure": total_uncovered,
            "weighted_gap_percent": weighted_gap,
            "review_priority": priority_actions,
        },
    }


def calculate_protection_score(*, gap_percent: float, runway_months: float | None, cash_reserve: float, monthly_expenses: float) -> dict[str, Any]:
    """Return a transparent 0-100 resilience score with component scores."""
    gap_component = max(0.0, min(100.0, 100.0 - float(gap_percent)))
    reserve_months = cash_reserve / monthly_expenses if monthly_expenses > 0 else 0.0
    reserve_component = max(0.0, min(100.0, reserve_months / 6.0 * 100.0))
    runway_value = runway_months if runway_months is not None else reserve_months
    runway_component = max(0.0, min(100.0, runway_value / 12.0 * 100.0))
    score = round(gap_component * 0.5 + reserve_component * 0.3 + runway_component * 0.2, 1)
    label = "strong" if score >= 75 else "developing" if score >= 50 else "attention needed"
    return {
        "score": score,
        "label": label,
        "components": {
            "coverage": round(gap_component, 1),
            "cash_reserve": round(reserve_component, 1),
            "runway": round(runway_component, 1),
        },
        "reserve_months": round(reserve_months, 1),
        "methodology": "50% coverage adequacy, 30% cash reserve up to 6 months, 20% runway up to 12 months.",
    }


def simulate_crisis(*, monthly_income: float, monthly_expenses: float, current_cash: float, revenue_drop_percent: float, expense_increase_percent: float, recovery_months: int) -> dict[str, Any]:
    """Project cash impact of a hypothetical revenue shock."""
    months = max(1, min(24, int(recovery_months)))
    stressed_income = max(0.0, monthly_income * (1.0 - revenue_drop_percent / 100.0))
    stressed_expenses = max(0.0, monthly_expenses * (1.0 + expense_increase_percent / 100.0))
    stressed_net = stressed_income - stressed_expenses
    baseline_net = monthly_income - monthly_expenses
    baseline_cash = current_cash
    stressed_cash = current_cash
    timeline = []
    for month in range(1, months + 1):
        baseline_cash += baseline_net
        stressed_cash += stressed_net
        timeline.append({"month": month, "baseline_cash": _amount(baseline_cash), "stressed_cash": _amount(stressed_cash)})
    return {
        "inputs": {"revenue_drop_percent": revenue_drop_percent, "expense_increase_percent": expense_increase_percent, "recovery_months": months},
        "baseline": {"monthly_income": _money(monthly_income), "monthly_expenses": _money(monthly_expenses), "monthly_net": _amount(baseline_net)},
        "stressed": {"monthly_income": _money(stressed_income), "monthly_expenses": _money(stressed_expenses), "monthly_net": _amount(stressed_net)},
        "impact": {"cash_difference_at_recovery": _amount(stressed_cash - baseline_cash), "lowest_stressed_cash": min(item["stressed_cash"] for item in timeline), "timeline": timeline},
        "disclaimer": "Hypothetical stress test based on entered assumptions; it is not a forecast or financial advice.",
    }
