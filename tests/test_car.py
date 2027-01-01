from decimal import Decimal

import pytest

from budget_scenarios.car import (
    CarCost,
    CarCostError,
    ElectricityUse,
    FuelUse,
    car_monthly_breakdown,
    car_monthly_cost,
    cash_depreciation,
    electricity_monthly_cost,
    fuel_monthly_cost,
    loan_payment,
    purchase_monthly_cost,
)


def test_zero_percent_loan_splits_principal_evenly() -> None:
    assert loan_payment(Decimal("12000"), Decimal("0"), 12) == Decimal("1000.00")
    assert loan_payment(Decimal("10000"), Decimal("0"), 3) == Decimal("3333.33")


def test_loan_annuity_matches_standard_formula() -> None:
    # 10_000 at 12% APR for 12 months: monthly rate 1%.
    # P * r * (1+r)^n / ((1+r)^n - 1) = 888.487886... -> 888.49
    assert loan_payment(Decimal("10000"), Decimal("12"), 12) == Decimal("888.49")


def test_leasing_uses_the_same_annuity_as_a_loan() -> None:
    loan = purchase_monthly_cost(
        "loan",
        months=48,
        principal=Decimal("24000"),
        annual_rate=Decimal("3.9"),
    )
    lease = purchase_monthly_cost(
        "leasing",
        months=48,
        principal=Decimal("24000"),
        annual_rate=Decimal("3.9"),
    )
    assert loan == lease
    assert loan == loan_payment(Decimal("24000"), Decimal("3.9"), 48)


def test_cash_purchase_uses_straight_line_depreciation() -> None:
    assert cash_depreciation(Decimal("30000"), Decimal("12000"), 60) == Decimal(
        "300.00"
    )
    assert purchase_monthly_cost(
        "cash",
        months=60,
        price=Decimal("30000"),
        residual=Decimal("12000"),
    ) == Decimal("300.00")


def test_cash_residual_equal_to_price_is_zero_depreciation() -> None:
    assert cash_depreciation(Decimal("15000"), Decimal("15000"), 36) == Decimal("0.00")


def test_rejects_negative_loan_inputs() -> None:
    with pytest.raises(CarCostError, match="principal must be zero or positive"):
        loan_payment(Decimal("-1"), Decimal("3"), 12)
    with pytest.raises(CarCostError, match="annual_rate must be zero or positive"):
        loan_payment(Decimal("1000"), Decimal("-0.1"), 12)


def test_rejects_non_positive_months() -> None:
    with pytest.raises(CarCostError, match="months must be a positive integer"):
        loan_payment(Decimal("1000"), Decimal("0"), 0)
    with pytest.raises(CarCostError, match="months must be a positive integer"):
        cash_depreciation(Decimal("1000"), Decimal("0"), -6)


def test_rejects_residual_above_price() -> None:
    with pytest.raises(CarCostError, match="residual must not exceed price"):
        cash_depreciation(Decimal("10000"), Decimal("10001"), 24)


def test_purchase_requires_matching_fields() -> None:
    with pytest.raises(CarCostError, match="loan purchase requires principal"):
        purchase_monthly_cost("loan", months=12, annual_rate=Decimal("2"))
    with pytest.raises(CarCostError, match="cash purchase requires residual"):
        purchase_monthly_cost("cash", months=12, price=Decimal("8000"))
    with pytest.raises(CarCostError, match="must not set cash fields"):
        purchase_monthly_cost(
            "loan",
            months=12,
            principal=Decimal("8000"),
            annual_rate=Decimal("2"),
            price=Decimal("8000"),
        )


def test_fuel_cost_from_distance_consumption_and_price() -> None:
    # 1_000 km * 6.5 l/100 km * 1.50 EUR/l = 97.50
    assert fuel_monthly_cost(
        Decimal("1000"), Decimal("6.5"), Decimal("1.50")
    ) == Decimal("97.50")


def test_electricity_cost_from_distance_consumption_and_price() -> None:
    # 1_200 km * 15 kWh/100 km * 0.25 EUR/kWh = 45.00
    assert electricity_monthly_cost(
        Decimal("1200"), Decimal("15"), Decimal("0.25")
    ) == Decimal("45.00")


def _ev_car(**overrides: object) -> CarCost:
    values: dict[str, object] = {
        "purchase": "cash",
        "months": 60,
        "price": Decimal("36000"),
        "residual": Decimal("18000"),
        "insurance_yearly": Decimal("720"),
        "registration_yearly": Decimal("180"),
        "km_per_month": Decimal("1000"),
        "maintenance_yearly": Decimal("360"),
        "electricity": ElectricityUse(
            kwh_per_100km=Decimal("16"), eur_per_kwh=Decimal("0.20")
        ),
    }
    values.update(overrides)
    return CarCost(**values)  # type: ignore[arg-type]


def test_yearly_insurance_registration_and_maintenance_become_monthly() -> None:
    breakdown = car_monthly_breakdown(_ev_car())
    assert breakdown.insurance == Decimal("60.00")
    assert breakdown.registration == Decimal("15.00")
    assert breakdown.maintenance == Decimal("30.00")


def test_ev_monthly_total_sums_each_component() -> None:
    breakdown = car_monthly_breakdown(_ev_car())
    # cash (36000-18000)/60 = 300; energy 1000*16/100*0.20 = 32
    assert breakdown.purchase == Decimal("300.00")
    assert breakdown.energy == Decimal("32.00")
    assert breakdown.total == Decimal("437.00")
    assert car_monthly_cost(_ev_car()) == Decimal("437.00")


def test_fuel_car_includes_loan_payment_and_petrol() -> None:
    car = CarCost(
        purchase="loan",
        months=12,
        principal=Decimal("12000"),
        annual_rate=Decimal("0"),
        insurance_yearly=Decimal("600"),
        registration_yearly=Decimal("120"),
        km_per_month=Decimal("1000"),
        maintenance_yearly=Decimal("480"),
        fuel=FuelUse(litres_per_100km=Decimal("5"), eur_per_litre=Decimal("1.60")),
    )
    breakdown = car_monthly_breakdown(car)
    assert breakdown.purchase == Decimal("1000.00")
    assert breakdown.energy == Decimal("80.00")
    assert breakdown.insurance == Decimal("50.00")
    assert breakdown.registration == Decimal("10.00")
    assert breakdown.maintenance == Decimal("40.00")
    assert breakdown.total == Decimal("1180.00")


def test_fuel_and_electricity_are_exclusive() -> None:
    with pytest.raises(CarCostError, match="exactly one of fuel"):
        _ev_car(
            fuel=FuelUse(
                litres_per_100km=Decimal("6"), eur_per_litre=Decimal("1.5")
            )
        )
    with pytest.raises(CarCostError, match="exactly one of fuel"):
        CarCost(
            purchase="cash",
            months=24,
            price=Decimal("10000"),
            residual=Decimal("4000"),
            insurance_yearly=Decimal("0"),
            registration_yearly=Decimal("0"),
            km_per_month=Decimal("0"),
            maintenance_yearly=Decimal("0"),
        )


def test_rejects_negative_energy_inputs() -> None:
    with pytest.raises(CarCostError, match="km_per_month must be zero or positive"):
        fuel_monthly_cost(Decimal("-10"), Decimal("6"), Decimal("1.5"))
    with pytest.raises(CarCostError, match="eur_per_kwh must be zero or positive"):
        electricity_monthly_cost(Decimal("100"), Decimal("15"), Decimal("-0.1"))
