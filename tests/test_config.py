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
        "Own flat, Tesla Model 3",
    ]

    shared = loaded.scenarios[0]
    assert shared.monthly["rent"] == Decimal("300")
    assert shared.monthly["car"] == Decimal("0")
    assert shared.savings.amount == Decimal("200")
    assert shared.savings.percent is None

    with_car = loaded.scenarios[2]
    assert with_car.car is not None
    assert with_car.car.purchase == "loan"
    assert with_car.car.principal == Decimal("36000")
    assert with_car.car.electricity is not None
    assert with_car.car.electricity.kwh_per_100km == Decimal("15")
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


def _write_car_scenario(path: Path, car_body: str) -> None:
    path.write_text(
        f"""
        [[scenarios]]
        name = "With car"
        rent = 800
        savings = 0

        [scenarios.car]
        {car_body}
        """,
        encoding="utf-8",
    )


EV_CAR = """
        purchase = "cash"
        price = 36000
        residual = 18000
        months = 60
        insurance_yearly = 720
        registration_yearly = 180
        km_per_month = 1000
        kwh_per_100km = 16
        eur_per_kwh = 0.20
        maintenance_yearly = 360
"""


def test_load_car_section(tmp_path: Path) -> None:
    path = tmp_path / "car.toml"
    _write_car_scenario(path, EV_CAR)

    scenario = load_scenarios(path).scenarios[0]
    assert scenario.car is not None
    assert scenario.car.purchase == "cash"
    assert scenario.car.price == Decimal("36000")
    assert scenario.car.electricity is not None
    assert scenario.car.electricity.kwh_per_100km == Decimal("16")
    assert scenario.monthly["car"] == Decimal("0")


def test_numeric_car_still_loads(tmp_path: Path) -> None:
    path = tmp_path / "flat.toml"
    path.write_text(
        """
        [[scenarios]]
        name = "Flat car"
        car = 180
        savings = 0
        """,
        encoding="utf-8",
    )

    scenario = load_scenarios(path).scenarios[0]
    assert scenario.car is None
    assert scenario.monthly["car"] == Decimal("180")


def test_car_section_rejects_missing_fields(tmp_path: Path) -> None:
    path = tmp_path / "missing.toml"
    _write_car_scenario(
        path,
        """
        purchase = "loan"
        principal = 20000
        annual_rate = 4
        months = 48
        insurance_yearly = 500
        registration_yearly = 150
        km_per_month = 800
        litres_per_100km = 6
        eur_per_litre = 1.5
        """,
    )

    with pytest.raises(ConfigError, match="missing maintenance_yearly"):
        load_scenarios(path)


def test_car_section_rejects_negative_values(tmp_path: Path) -> None:
    path = tmp_path / "negative-car.toml"
    _write_car_scenario(
        path, EV_CAR.replace("km_per_month = 1000", "km_per_month = -5")
    )

    with pytest.raises(ConfigError, match="zero or positive"):
        load_scenarios(path)


def test_car_section_rejects_fuel_and_electricity_together(tmp_path: Path) -> None:
    path = tmp_path / "both.toml"
    _write_car_scenario(
        path,
        EV_CAR + "\n        litres_per_100km = 6\n        eur_per_litre = 1.5\n",
    )

    with pytest.raises(ConfigError, match="not both"):
        load_scenarios(path)


def test_car_section_requires_energy_inputs(tmp_path: Path) -> None:
    path = tmp_path / "no-energy.toml"
    _write_car_scenario(
        path,
        """
        purchase = "leasing"
        principal = 18000
        annual_rate = 0
        months = 36
        insurance_yearly = 400
        registration_yearly = 120
        km_per_month = 900
        maintenance_yearly = 300
        """,
    )

    with pytest.raises(ConfigError, match="set fuel .* or electricity"):
        load_scenarios(path)


def test_loan_car_requires_principal(tmp_path: Path) -> None:
    path = tmp_path / "loan.toml"
    _write_car_scenario(
        path,
        """
        purchase = "loan"
        annual_rate = 3.5
        months = 48
        insurance_yearly = 500
        registration_yearly = 150
        km_per_month = 800
        litres_per_100km = 6
        eur_per_litre = 1.5
        maintenance_yearly = 240
        """,
    )

    with pytest.raises(ConfigError, match="missing principal"):
        load_scenarios(path)


def test_cash_car_rejects_residual_above_price(tmp_path: Path) -> None:
    path = tmp_path / "residual.toml"
    _write_car_scenario(path, EV_CAR.replace("residual = 18000", "residual = 40000"))

    with pytest.raises(ConfigError, match="residual must not exceed price"):
        load_scenarios(path)
