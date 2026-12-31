from decimal import Decimal
from pathlib import Path

import pytest

from budget_scenarios.config import ConfigError, load_scenarios

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "scenarios.toml"


def test_load_example_file() -> None:
    loaded = load_scenarios(EXAMPLES)

    assert loaded.currency == "EUR"
    assert [scenario.name for scenario in loaded.scenarios] == [
        "Shared flat, no car",
        "Own flat, no car",
        "Own flat, with car",
    ]

    shared = loaded.scenarios[0]
    assert shared.monthly["rent"] == Decimal("300")
    assert shared.monthly["car"] == Decimal("0")
    assert shared.savings.amount == Decimal("200")
    assert shared.savings.percent is None

    with_car = loaded.scenarios[2]
    assert with_car.monthly["car"] == Decimal("180")
    assert with_car.yearly["car_insurance"] == Decimal("540")
    assert with_car.savings.percent == Decimal("10")


def test_missing_categories_default_to_zero(tmp_path: Path) -> None:
    path = tmp_path / "minimal.toml"
    path.write_text(
        """
        [[scenarios]]
        name = "Rent only"
        rent = 500
        savings = 100
        """,
        encoding="utf-8",
    )

    scenario = load_scenarios(path).scenarios[0]
    assert scenario.monthly["rent"] == Decimal("500")
    assert scenario.monthly["food"] == Decimal("0")
    assert scenario.yearly == {}


def test_rejects_both_savings_forms(tmp_path: Path) -> None:
    path = tmp_path / "bad.toml"
    path.write_text(
        """
        [[scenarios]]
        name = "Broken"
        rent = 300
        savings = 100
        savings_percent = 10
        """,
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="exactly one of savings"):
        load_scenarios(path)


def test_rejects_negative_amount(tmp_path: Path) -> None:
    path = tmp_path / "negative.toml"
    path.write_text(
        """
        [[scenarios]]
        name = "Broken"
        rent = -1
        savings = 0
        """,
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="zero or positive"):
        load_scenarios(path)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_scenarios(tmp_path / "missing.toml")
