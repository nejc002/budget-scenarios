"""Load and validate scenario files written in TOML."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from budget_scenarios.car import (
    ANNUITY_PURCHASES,
    PURCHASE_KINDS,
    CarCost,
    CarCostError,
    ElectricityUse,
    FuelUse,
)

COST_CATEGORIES = ("rent", "car", "food", "utilities", "subscriptions", "other")
SCENARIO_KEYS = frozenset(
    {"name", *COST_CATEGORIES, "savings", "savings_percent", "yearly"}
)
FILE_KEYS = frozenset({"currency", "scenarios"})


class ConfigError(ValueError):
    """Raised when a scenario file is missing or invalid."""


@dataclass(frozen=True)
class SavingsTarget:
    """A monthly savings goal: a fixed euro amount, or a percent of net income."""

    amount: Decimal | None = None
    percent: Decimal | None = None

    def __post_init__(self) -> None:
        has_amount = self.amount is not None
        has_percent = self.percent is not None
        if has_amount == has_percent:
            raise ConfigError(
                "savings target must set exactly one of amount or percent"
            )


CAR_KEYS = frozenset(
    {
        "purchase",
        "months",
        "principal",
        "annual_rate",
        "price",
        "residual",
        "insurance_yearly",
        "registration_yearly",
        "km_per_month",
        "maintenance_yearly",
        "litres_per_100km",
        "eur_per_litre",
        "kwh_per_100km",
        "eur_per_kwh",
    }
)
FUEL_KEYS = ("litres_per_100km", "eur_per_litre")
ELECTRICITY_KEYS = ("kwh_per_100km", "eur_per_kwh")
LOAN_KEYS = ("principal", "annual_rate")
CASH_KEYS = ("price", "residual")
CAR_REQUIRED = (
    "purchase",
    "months",
    "insurance_yearly",
    "registration_yearly",
    "km_per_month",
    "maintenance_yearly",
)


@dataclass(frozen=True)
class Scenario:
    name: str
    monthly: dict[str, Decimal]
    yearly: dict[str, Decimal]
    savings: SavingsTarget
    car: CarCost | None = None


@dataclass(frozen=True)
class ScenarioFile:
    currency: str
    scenarios: tuple[Scenario, ...]


def load_scenarios(path: str | Path) -> ScenarioFile:
    """Read a TOML scenario file and return validated scenarios."""
    file_path = Path(path)
    try:
        raw_text = file_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ConfigError(f"scenario file not found: {file_path}") from exc
    except OSError as exc:
        raise ConfigError(f"could not read scenario file {file_path}: {exc}") from exc

    try:
        data = tomllib.loads(raw_text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid TOML in {file_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError("scenario file must be a TOML table")

    unknown = set(data) - FILE_KEYS
    if unknown:
        names = ", ".join(sorted(unknown))
        raise ConfigError(f"unknown top-level keys: {names}")

    currency = data.get("currency", "EUR")
    if not isinstance(currency, str) or not currency.strip():
        raise ConfigError("currency must be a non-empty string")

    raw_scenarios = data.get("scenarios")
    if not isinstance(raw_scenarios, list) or not raw_scenarios:
        raise ConfigError("file must contain at least one [[scenarios]] table")

    scenarios = tuple(
        _parse_scenario(item, index)
        for index, item in enumerate(raw_scenarios, start=1)
    )
    names = [scenario.name for scenario in scenarios]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ConfigError(f"duplicate scenario names: {', '.join(duplicates)}")

    return ScenarioFile(currency=currency.strip(), scenarios=scenarios)


def _parse_scenario(raw: object, index: int) -> Scenario:
    label = f"scenarios[{index}]"
    if not isinstance(raw, dict):
        raise ConfigError(f"{label} must be a table")

    unknown = set(raw) - SCENARIO_KEYS
    if unknown:
        names = ", ".join(sorted(unknown))
        raise ConfigError(f"{label}: unknown keys: {names}")

    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ConfigError(f"{label}: name must be a non-empty string")
    name = name.strip()
    label = f"scenario {name!r}"

    monthly = {
        category: _parse_amount(
            raw.get(category, 0), f"{label}: {category}", allow_missing=True
        )
        for category in COST_CATEGORIES
        if category != "car"
    }
    car_model, monthly_car = _parse_car(raw.get("car", 0), label)
    monthly["car"] = monthly_car
    yearly = _parse_yearly(raw.get("yearly", {}), label)
    savings = _parse_savings(raw, label)
    return Scenario(
        name=name, monthly=monthly, yearly=yearly, savings=savings, car=car_model
    )


def _parse_car(raw: object, label: str) -> tuple[CarCost | None, Decimal]:
    if isinstance(raw, dict):
        return _parse_car_section(raw, label), Decimal("0")
    return None, _parse_amount(raw, f"{label}: car", allow_missing=True)


def _parse_car_section(raw: dict, label: str) -> CarCost:
    car_label = f"{label}: car"
    unknown = set(raw) - CAR_KEYS
    if unknown:
        names = ", ".join(sorted(unknown))
        raise ConfigError(f"{car_label}: unknown keys: {names}")

    missing = [key for key in CAR_REQUIRED if key not in raw]
    if missing:
        raise ConfigError(f"{car_label}: missing {', '.join(missing)}")

    purchase = raw["purchase"]
    if not isinstance(purchase, str) or purchase not in PURCHASE_KINDS:
        allowed = ", ".join(sorted(PURCHASE_KINDS))
        raise ConfigError(f"{car_label}: purchase must be one of: {allowed}")

    months = _parse_months(raw["months"], f"{car_label}.months")
    insurance_yearly = _parse_amount(
        raw["insurance_yearly"], f"{car_label}.insurance_yearly"
    )
    registration_yearly = _parse_amount(
        raw["registration_yearly"], f"{car_label}.registration_yearly"
    )
    km_per_month = _parse_amount(raw["km_per_month"], f"{car_label}.km_per_month")
    maintenance_yearly = _parse_amount(
        raw["maintenance_yearly"], f"{car_label}.maintenance_yearly"
    )

    principal = annual_rate = price = residual = None
    if purchase in ANNUITY_PURCHASES:
        _reject_keys(raw, CASH_KEYS, car_label, f"{purchase} purchase")
        principal = _require_amount(raw, "principal", car_label)
        annual_rate = _require_amount(raw, "annual_rate", car_label)
    else:
        _reject_keys(raw, LOAN_KEYS, car_label, "cash purchase")
        price = _require_amount(raw, "price", car_label)
        residual = _require_amount(raw, "residual", car_label)

    fuel, electricity = _parse_car_energy(raw, car_label)

    try:
        return CarCost(
            purchase=purchase,
            months=months,
            insurance_yearly=insurance_yearly,
            registration_yearly=registration_yearly,
            km_per_month=km_per_month,
            maintenance_yearly=maintenance_yearly,
            principal=principal,
            annual_rate=annual_rate,
            price=price,
            residual=residual,
            fuel=fuel,
            electricity=electricity,
        )
    except CarCostError as exc:
        raise ConfigError(f"{car_label}: {exc}") from exc


def _parse_car_energy(
    raw: dict, car_label: str
) -> tuple[FuelUse | None, ElectricityUse | None]:
    has_fuel = any(key in raw for key in FUEL_KEYS)
    has_electricity = any(key in raw for key in ELECTRICITY_KEYS)
    if has_fuel and has_electricity:
        raise ConfigError(
            f"{car_label}: set fuel (litres_per_100km, eur_per_litre) or "
            "electricity (kwh_per_100km, eur_per_kwh), not both"
        )
    if not has_fuel and not has_electricity:
        raise ConfigError(
            f"{car_label}: set fuel (litres_per_100km, eur_per_litre) or "
            "electricity (kwh_per_100km, eur_per_kwh)"
        )
    if has_fuel:
        litres = _require_amount(raw, "litres_per_100km", car_label)
        price = _require_amount(raw, "eur_per_litre", car_label)
        return FuelUse(litres_per_100km=litres, eur_per_litre=price), None
    kwh = _require_amount(raw, "kwh_per_100km", car_label)
    rate = _require_amount(raw, "eur_per_kwh", car_label)
    return None, ElectricityUse(kwh_per_100km=kwh, eur_per_kwh=rate)


def _require_amount(raw: dict, key: str, car_label: str) -> Decimal:
    if key not in raw:
        raise ConfigError(f"{car_label}: missing {key}")
    return _parse_amount(raw[key], f"{car_label}.{key}")


def _reject_keys(
    raw: dict, keys: tuple[str, ...], car_label: str, purchase_label: str
) -> None:
    present = [key for key in keys if key in raw]
    if present:
        raise ConfigError(
            f"{car_label}: {purchase_label} must not set {', '.join(present)}"
        )


def _parse_months(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{label} must be a positive integer")
    if value <= 0:
        raise ConfigError(f"{label} must be a positive integer")
    return value


def _parse_yearly(raw: object, label: str) -> dict[str, Decimal]:
    if raw in ({}, None):
        return {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{label}: yearly must be a table of named amounts")

    yearly: dict[str, Decimal] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not key.strip():
            raise ConfigError(f"{label}: yearly item names must be non-empty strings")
        yearly[key] = _parse_amount(value, f"{label}: yearly.{key}")
    return yearly


def _parse_savings(raw: dict, label: str) -> SavingsTarget:
    has_amount = "savings" in raw
    has_percent = "savings_percent" in raw
    if has_amount == has_percent:
        raise ConfigError(
            f"{label}: set exactly one of savings (EUR per month) "
            "or savings_percent (percent of net income)"
        )
    if has_amount:
        amount = _parse_amount(raw["savings"], f"{label}: savings")
        return SavingsTarget(amount=amount)
    percent = _parse_amount(raw["savings_percent"], f"{label}: savings_percent")
    if percent >= 100:
        raise ConfigError(f"{label}: savings_percent must be less than 100")
    return SavingsTarget(percent=percent)


def _parse_amount(value: object, label: str, *, allow_missing: bool = False) -> Decimal:
    if value is None and allow_missing:
        return Decimal("0")
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError(f"{label} must be a number")
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ConfigError(f"{label} must be a number") from exc
    if amount < 0:
        raise ConfigError(f"{label} must be zero or positive")
    return amount
