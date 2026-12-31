"""Load and validate scenario files written in TOML."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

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


@dataclass(frozen=True)
class Scenario:
    name: str
    monthly: dict[str, Decimal]
    yearly: dict[str, Decimal]
    savings: SavingsTarget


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
    }
    yearly = _parse_yearly(raw.get("yearly", {}), label)
    savings = _parse_savings(raw, label)
    return Scenario(name=name, monthly=monthly, yearly=yearly, savings=savings)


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
