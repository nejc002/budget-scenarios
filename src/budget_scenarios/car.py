"""Monthly car purchase cost: loan or leasing annuity, or cash depreciation."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

CENTS = Decimal("0.01")
MONTHS_PER_YEAR = Decimal("12")
HUNDRED = Decimal("100")
ANNUITY_PURCHASES = frozenset({"loan", "leasing"})
PURCHASE_KINDS = frozenset({"loan", "leasing", "cash"})


class CarCostError(ValueError):
    """Raised when car cost inputs are missing or invalid."""


def money(value: Decimal) -> Decimal:
    """Round a euro amount to cents, half up."""
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)


def require_non_negative(value: Decimal, label: str) -> Decimal:
    if value < 0:
        raise CarCostError(f"{label} must be zero or positive")
    return value


def require_positive_months(months: int, label: str = "months") -> int:
    if not isinstance(months, int) or isinstance(months, bool) or months <= 0:
        raise CarCostError(f"{label} must be a positive integer")
    return months


def loan_payment(
    principal: Decimal, annual_rate_percent: Decimal, months: int
) -> Decimal:
    """Monthly annuity payment for a loan or lease.

    ``annual_rate_percent`` is the yearly interest rate in percent (4.5 means
    4.5%). A 0% rate splits the principal evenly across the term.
    """
    require_non_negative(principal, "principal")
    require_non_negative(annual_rate_percent, "annual_rate")
    require_positive_months(months)

    if annual_rate_percent == 0:
        return money(principal / Decimal(months))

    monthly_rate = annual_rate_percent / HUNDRED / MONTHS_PER_YEAR
    growth = (Decimal("1") + monthly_rate) ** months
    payment = principal * monthly_rate * growth / (growth - Decimal("1"))
    return money(payment)


def cash_depreciation(price: Decimal, residual: Decimal, months: int) -> Decimal:
    """Straight-line monthly depreciation: (price - residual) / months."""
    require_non_negative(price, "price")
    require_non_negative(residual, "residual")
    require_positive_months(months)
    if residual > price:
        raise CarCostError("residual must not exceed price")
    return money((price - residual) / Decimal(months))


def purchase_monthly_cost(
    purchase: str,
    *,
    months: int,
    principal: Decimal | None = None,
    annual_rate: Decimal | None = None,
    price: Decimal | None = None,
    residual: Decimal | None = None,
) -> Decimal:
    """Monthly purchase cost for loan, leasing, or cash."""
    if purchase not in PURCHASE_KINDS:
        allowed = ", ".join(sorted(PURCHASE_KINDS))
        raise CarCostError(f"purchase must be one of: {allowed}")

    if purchase in ANNUITY_PURCHASES:
        if principal is None:
            raise CarCostError(f"{purchase} purchase requires principal")
        if annual_rate is None:
            raise CarCostError(f"{purchase} purchase requires annual_rate")
        if price is not None or residual is not None:
            raise CarCostError(
                f"{purchase} purchase must not set cash fields price or residual"
            )
        return loan_payment(principal, annual_rate, months)

    if price is None:
        raise CarCostError("cash purchase requires price")
    if residual is None:
        raise CarCostError("cash purchase requires residual")
    if principal is not None or annual_rate is not None:
        raise CarCostError(
            "cash purchase must not set loan fields principal or annual_rate"
        )
    return cash_depreciation(price, residual, months)
