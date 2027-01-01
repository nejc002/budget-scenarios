from decimal import Decimal

import pytest

from budget_scenarios.car import (
    CarCostError,
    cash_depreciation,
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
