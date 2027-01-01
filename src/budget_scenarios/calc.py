"""Compute monthly costs, savings, and required net income."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from budget_scenarios.car import car_monthly_cost
from budget_scenarios.config import COST_CATEGORIES, Scenario, ScenarioFile

CENTS = Decimal("0.01")
MONTHS_PER_YEAR = Decimal("12")
HUNDRED = Decimal("100")


@dataclass(frozen=True)
class ScenarioResult:
    name: str
    monthly_costs: dict[str, Decimal]
    yearly_as_monthly: Decimal
    total_monthly_costs: Decimal
    savings_target: Decimal
    required_net_income: Decimal


def money(value: Decimal) -> Decimal:
    """Round a euro amount to cents, half up."""
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)


def yearly_to_monthly(yearly_total: Decimal) -> Decimal:
    return money(yearly_total / MONTHS_PER_YEAR)


def evaluate_scenario(scenario: Scenario) -> ScenarioResult:
    monthly_costs = {
        category: money(scenario.monthly[category]) for category in COST_CATEGORIES
    }
    if scenario.car is not None:
        monthly_costs["car"] = car_monthly_cost(scenario.car)
    yearly_total = sum(scenario.yearly.values(), start=Decimal("0"))
    yearly_as_monthly = yearly_to_monthly(yearly_total)
    total_monthly_costs = money(
        sum(monthly_costs.values(), start=Decimal("0")) + yearly_as_monthly
    )

    if scenario.savings.amount is not None:
        savings_target = money(scenario.savings.amount)
        required_net_income = money(total_monthly_costs + savings_target)
    else:
        percent = scenario.savings.percent
        assert percent is not None
        share = percent / HUNDRED
        required_net_income = money(total_monthly_costs / (Decimal("1") - share))
        savings_target = money(required_net_income - total_monthly_costs)

    return ScenarioResult(
        name=scenario.name,
        monthly_costs=monthly_costs,
        yearly_as_monthly=yearly_as_monthly,
        total_monthly_costs=total_monthly_costs,
        savings_target=savings_target,
        required_net_income=required_net_income,
    )


def evaluate_file(scenario_file: ScenarioFile) -> tuple[ScenarioResult, ...]:
    return tuple(evaluate_scenario(scenario) for scenario in scenario_file.scenarios)
