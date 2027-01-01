from decimal import Decimal

from budget_scenarios.calc import evaluate_scenario, yearly_to_monthly
from budget_scenarios.car import CarCost, ElectricityUse, car_monthly_cost
from budget_scenarios.config import COST_CATEGORIES, SavingsTarget, Scenario


def _scenario(
    *,
    name: str = "Test",
    savings: SavingsTarget | None = None,
    yearly: dict[str, Decimal] | None = None,
    car_model: CarCost | None = None,
    **costs: int | str,
) -> Scenario:
    monthly = {category: Decimal("0") for category in COST_CATEGORIES}
    for category, value in costs.items():
        monthly[category] = Decimal(str(value))
    return Scenario(
        name=name,
        monthly=monthly,
        yearly=yearly or {},
        savings=savings or SavingsTarget(amount=Decimal("0")),
        car=car_model,
    )


def test_yearly_items_convert_to_monthly() -> None:
    assert yearly_to_monthly(Decimal("540")) == Decimal("45.00")
    assert yearly_to_monthly(Decimal("100")) == Decimal("8.33")


def test_fixed_savings_adds_to_monthly_costs() -> None:
    result = evaluate_scenario(
        _scenario(
            rent=300,
            food=280,
            utilities=90,
            subscriptions=25,
            other=60,
            savings=SavingsTarget(amount=Decimal("200")),
        )
    )

    assert result.total_monthly_costs == Decimal("755.00")
    assert result.savings_target == Decimal("200.00")
    assert result.required_net_income == Decimal("955.00")


def test_percent_savings_is_share_of_required_net() -> None:
    result = evaluate_scenario(
        _scenario(
            rent=800,
            food=280,
            utilities=140,
            subscriptions=40,
            other=80,
            savings=SavingsTarget(percent=Decimal("10")),
        )
    )

    # 1340 / 0.9 = 1488.888... -> 1488.89; savings is the remainder.
    assert result.total_monthly_costs == Decimal("1340.00")
    assert result.required_net_income == Decimal("1488.89")
    assert result.savings_target == Decimal("148.89")


def test_yearly_costs_are_included_in_required_income() -> None:
    result = evaluate_scenario(
        _scenario(
            rent=800,
            car=180,
            food=280,
            utilities=140,
            subscriptions=40,
            other=80,
            yearly={
                "car_insurance": Decimal("540"),
                "car_registration": Decimal("180"),
            },
            savings=SavingsTarget(percent=Decimal("10")),
        )
    )

    assert result.yearly_as_monthly == Decimal("60.00")
    assert result.total_monthly_costs == Decimal("1580.00")
    assert result.required_net_income == Decimal("1755.56")
    assert result.savings_target == Decimal("175.56")


def test_car_section_replaces_flat_car_amount() -> None:
    car = CarCost(
        purchase="cash",
        months=60,
        price=Decimal("36000"),
        residual=Decimal("18000"),
        insurance_yearly=Decimal("720"),
        registration_yearly=Decimal("180"),
        km_per_month=Decimal("1000"),
        maintenance_yearly=Decimal("360"),
        electricity=ElectricityUse(
            kwh_per_100km=Decimal("16"), eur_per_kwh=Decimal("0.20")
        ),
    )
    result = evaluate_scenario(
        _scenario(
            rent=800,
            car=0,
            food=280,
            savings=SavingsTarget(amount=Decimal("0")),
            car_model=car,
        )
    )

    assert result.monthly_costs["car"] == car_monthly_cost(car)
    assert result.monthly_costs["car"] == Decimal("437.00")
    assert result.total_monthly_costs == Decimal("1517.00")
    assert result.required_net_income == Decimal("1517.00")


def test_zero_savings_requires_only_costs() -> None:
    result = evaluate_scenario(
        _scenario(rent=400, savings=SavingsTarget(amount=Decimal("0")))
    )

    assert result.total_monthly_costs == Decimal("400.00")
    assert result.required_net_income == Decimal("400.00")
    assert result.savings_target == Decimal("0.00")
