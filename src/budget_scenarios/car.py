"""Monthly car cost from purchase, energy, insurance, and maintenance."""

from __future__ import annotations

from dataclasses import dataclass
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


def yearly_to_monthly(yearly_amount: Decimal, label: str) -> Decimal:
    require_non_negative(yearly_amount, label)
    return money(yearly_amount / MONTHS_PER_YEAR)


def fuel_monthly_cost(
    km_per_month: Decimal, litres_per_100km: Decimal, eur_per_litre: Decimal
) -> Decimal:
    """Monthly fuel cost from distance, consumption, and price per litre."""
    require_non_negative(km_per_month, "km_per_month")
    require_non_negative(litres_per_100km, "litres_per_100km")
    require_non_negative(eur_per_litre, "eur_per_litre")
    litres = km_per_month * litres_per_100km / HUNDRED
    return money(litres * eur_per_litre)


def electricity_monthly_cost(
    km_per_month: Decimal, kwh_per_100km: Decimal, eur_per_kwh: Decimal
) -> Decimal:
    """Monthly charging cost from distance, consumption, and price per kWh."""
    require_non_negative(km_per_month, "km_per_month")
    require_non_negative(kwh_per_100km, "kwh_per_100km")
    require_non_negative(eur_per_kwh, "eur_per_kwh")
    kwh = km_per_month * kwh_per_100km / HUNDRED
    return money(kwh * eur_per_kwh)


@dataclass(frozen=True)
class FuelUse:
    litres_per_100km: Decimal
    eur_per_litre: Decimal


@dataclass(frozen=True)
class ElectricityUse:
    kwh_per_100km: Decimal
    eur_per_kwh: Decimal


@dataclass(frozen=True)
class CarCost:
    """Inputs that turn a car into a monthly cost."""

    purchase: str
    months: int
    insurance_yearly: Decimal
    registration_yearly: Decimal
    km_per_month: Decimal
    maintenance_yearly: Decimal
    principal: Decimal | None = None
    annual_rate: Decimal | None = None
    price: Decimal | None = None
    residual: Decimal | None = None
    fuel: FuelUse | None = None
    electricity: ElectricityUse | None = None

    def __post_init__(self) -> None:
        if (self.fuel is None) == (self.electricity is None):
            raise CarCostError(
                "car must set exactly one of fuel "
                "(litres_per_100km, eur_per_litre) or electricity "
                "(kwh_per_100km, eur_per_kwh)"
            )
        purchase_monthly_cost(
            self.purchase,
            months=self.months,
            principal=self.principal,
            annual_rate=self.annual_rate,
            price=self.price,
            residual=self.residual,
        )
        yearly_to_monthly(self.insurance_yearly, "insurance_yearly")
        yearly_to_monthly(self.registration_yearly, "registration_yearly")
        yearly_to_monthly(self.maintenance_yearly, "maintenance_yearly")
        energy_monthly_cost(self)


@dataclass(frozen=True)
class CarMonthlyBreakdown:
    purchase: Decimal
    insurance: Decimal
    registration: Decimal
    energy: Decimal
    maintenance: Decimal
    total: Decimal


def energy_monthly_cost(car: CarCost) -> Decimal:
    if car.fuel is not None:
        return fuel_monthly_cost(
            car.km_per_month, car.fuel.litres_per_100km, car.fuel.eur_per_litre
        )
    assert car.electricity is not None
    return electricity_monthly_cost(
        car.km_per_month,
        car.electricity.kwh_per_100km,
        car.electricity.eur_per_kwh,
    )


def car_monthly_breakdown(car: CarCost) -> CarMonthlyBreakdown:
    purchase = purchase_monthly_cost(
        car.purchase,
        months=car.months,
        principal=car.principal,
        annual_rate=car.annual_rate,
        price=car.price,
        residual=car.residual,
    )
    insurance = yearly_to_monthly(car.insurance_yearly, "insurance_yearly")
    registration = yearly_to_monthly(car.registration_yearly, "registration_yearly")
    energy = energy_monthly_cost(car)
    maintenance = yearly_to_monthly(car.maintenance_yearly, "maintenance_yearly")
    total = money(purchase + insurance + registration + energy + maintenance)
    return CarMonthlyBreakdown(
        purchase=purchase,
        insurance=insurance,
        registration=registration,
        energy=energy,
        maintenance=maintenance,
        total=total,
    )


def car_monthly_cost(car: CarCost) -> Decimal:
    return car_monthly_breakdown(car).total
