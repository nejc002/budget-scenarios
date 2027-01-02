"""Estimate Slovenian monthly net pay from gross, and the reverse."""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

CENTS = Decimal("0.01")
HUNDRED = Decimal("100")
DEFAULT_TAX_DATA = (
    Path(__file__).resolve().parents[2] / "data" / "si_tax_2027.json"
)


class TaxDataError(ValueError):
    """Raised when the Slovenian tax data file is missing or invalid."""


@dataclass(frozen=True)
class TaxBracket:
    up_to: Decimal | None
    base_tax: Decimal
    rate_percent: Decimal
    threshold: Decimal


@dataclass(frozen=True)
class IncreasedAllowance:
    monthly_gross_limit: Decimal
    formula_constant: Decimal
    formula_factor: Decimal


@dataclass(frozen=True)
class SloveniaTaxTable:
    year: int
    pension_rate: Decimal
    health_rate: Decimal
    long_term_care_rate: Decimal
    parental_rate: Decimal
    unemployment_rate: Decimal
    compulsory_health_contribution: Decimal
    general_allowance_monthly: Decimal
    increased_allowance: IncreasedAllowance
    monthly_brackets: tuple[TaxBracket, ...]


@dataclass(frozen=True)
class PayBreakdown:
    gross: Decimal
    employee_contributions: Decimal
    compulsory_health_contribution: Decimal
    general_allowance: Decimal
    taxable_base: Decimal
    income_tax: Decimal
    net: Decimal


def money(value: Decimal) -> Decimal:
    """Round a euro amount to cents, half up."""
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)


def load_tax_table(path: str | Path | None = None) -> SloveniaTaxTable:
    """Load the versioned Slovenian tax table from JSON."""
    file_path = Path(path) if path is not None else DEFAULT_TAX_DATA
    try:
        raw_text = file_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise TaxDataError(f"tax data file not found: {file_path}") from exc
    except OSError as exc:
        raise TaxDataError(f"could not read tax data file {file_path}: {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise TaxDataError(f"invalid JSON in {file_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise TaxDataError("tax data file must be a JSON object")

    try:
        contributions = data["employee_contributions"]
        ozp = data["compulsory_health_contribution"]
        allowance = data["general_allowance"]
        increased = allowance["increased"]
        brackets = data["income_tax_brackets_monthly"]
        year = int(data["year"])
    except (KeyError, TypeError, ValueError) as exc:
        raise TaxDataError(
            f"tax data file {file_path} is missing required fields"
        ) from exc

    if not isinstance(brackets, list) or not brackets:
        raise TaxDataError("income_tax_brackets_monthly must be a non-empty list")

    return SloveniaTaxTable(
        year=year,
        pension_rate=_percent(contributions, "pension_percent"),
        health_rate=_percent(contributions, "health_percent"),
        long_term_care_rate=_percent(contributions, "long_term_care_percent"),
        parental_rate=_percent(contributions, "parental_percent"),
        unemployment_rate=_percent(contributions, "unemployment_percent"),
        compulsory_health_contribution=_amount(ozp, "amount_eur"),
        general_allowance_monthly=_amount(allowance, "monthly_eur"),
        increased_allowance=IncreasedAllowance(
            monthly_gross_limit=_amount(increased, "monthly_gross_limit_eur"),
            formula_constant=_amount(increased, "formula_constant_eur"),
            formula_factor=_amount(increased, "formula_factor"),
        ),
        monthly_brackets=tuple(_parse_bracket(item) for item in brackets),
    )


def gross_to_net(
    gross: Decimal, table: SloveniaTaxTable | None = None
) -> PayBreakdown:
    """Monthly net pay for a resident employee of a main employer."""
    if gross < 0:
        raise ValueError("gross must be zero or positive")

    rates = table if table is not None else load_tax_table()
    gross = money(gross)
    contributions = _employee_contributions(gross, rates)
    ozp = rates.compulsory_health_contribution if gross > 0 else Decimal("0.00")
    allowance = general_allowance(gross, rates)
    taxable_base = money(gross - contributions - ozp - allowance)
    if taxable_base < 0:
        taxable_base = Decimal("0.00")
    income_tax = income_tax_on_base(taxable_base, rates)
    net = money(gross - contributions - ozp - income_tax)
    return PayBreakdown(
        gross=gross,
        employee_contributions=contributions,
        compulsory_health_contribution=ozp,
        general_allowance=allowance,
        taxable_base=taxable_base,
        income_tax=income_tax,
        net=net,
    )


def net_to_gross(
    required_net: Decimal, table: SloveniaTaxTable | None = None
) -> Decimal:
    """Smallest monthly gross whose estimated net is at least ``required_net``."""
    if required_net < 0:
        raise ValueError("required net must be zero or positive")

    rates = table if table is not None else load_tax_table()
    target = money(required_net)
    if target == 0:
        return Decimal("0.00")

    low = 0
    high = max(int((target * 3) / CENTS), int((target + Decimal("1000")) / CENTS))
    while gross_to_net(_from_cents(high), rates).net < target:
        high *= 2
        if high > 10**12:
            raise ValueError("could not invert net to gross")

    while low < high:
        mid = (low + high) // 2
        if gross_to_net(_from_cents(mid), rates).net >= target:
            high = mid
        else:
            low = mid + 1
    return _from_cents(low)


def general_allowance(gross: Decimal, table: SloveniaTaxTable) -> Decimal:
    """Monthly general allowance, including the increased amount for lower pay."""
    if gross <= 0:
        return Decimal("0.00")
    monthly = table.general_allowance_monthly
    increased = table.increased_allowance
    if gross <= increased.monthly_gross_limit:
        extra = increased.formula_constant - increased.formula_factor * gross
        return money(monthly + extra)
    return monthly


def income_tax_on_base(taxable_base: Decimal, table: SloveniaTaxTable) -> Decimal:
    """Monthly advance income tax from the 1/12 statutory scale."""
    if taxable_base <= 0:
        return Decimal("0.00")
    for bracket in table.monthly_brackets:
        if bracket.up_to is None or taxable_base <= bracket.up_to:
            extra = taxable_base - bracket.threshold
            tax = bracket.base_tax + extra * bracket.rate_percent / HUNDRED
            return money(tax)
    raise TaxDataError("monthly tax brackets do not cover the taxable base")


def _employee_contributions(gross: Decimal, table: SloveniaTaxTable) -> Decimal:
    rates = (
        table.pension_rate,
        table.health_rate,
        table.long_term_care_rate,
        table.parental_rate,
        table.unemployment_rate,
    )
    total = sum((money(gross * rate / HUNDRED) for rate in rates), start=Decimal("0"))
    return money(total)


def _parse_bracket(raw: object) -> TaxBracket:
    if not isinstance(raw, dict):
        raise TaxDataError("each tax bracket must be an object")
    up_to_raw = raw.get("up_to_eur")
    up_to = None if up_to_raw is None else _decimal(up_to_raw, "up_to_eur")
    return TaxBracket(
        up_to=up_to,
        base_tax=_decimal(raw.get("base_tax_eur"), "base_tax_eur"),
        rate_percent=_decimal(raw.get("rate_percent"), "rate_percent"),
        threshold=_decimal(raw.get("threshold_eur"), "threshold_eur"),
    )


def _percent(raw: object, key: str) -> Decimal:
    if not isinstance(raw, dict):
        raise TaxDataError("employee_contributions must be an object")
    return _decimal(raw.get(key), key)


def _amount(raw: object, key: str) -> Decimal:
    if not isinstance(raw, dict):
        raise TaxDataError(f"missing object for {key}")
    return _decimal(raw.get(key), key)


def _decimal(value: object, label: str) -> Decimal:
    if value is None or isinstance(value, bool):
        raise TaxDataError(f"{label} must be a number")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise TaxDataError(f"{label} must be a number") from exc
    if amount < 0:
        raise TaxDataError(f"{label} must be zero or positive")
    return amount


def _from_cents(cents: int) -> Decimal:
    return (Decimal(cents) * CENTS).quantize(CENTS)
