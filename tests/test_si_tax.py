from decimal import Decimal
from pathlib import Path

import pytest

from budget_scenarios.si_tax import (
    TaxDataError,
    gross_to_net,
    load_tax_table,
    net_to_gross,
)

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "si_tax_2027.json"


def test_load_2027_tax_table() -> None:
    table = load_tax_table(DATA_FILE)

    assert table.year == 2027
    assert table.pension_rate == Decimal("15.50")
    assert table.health_rate == Decimal("6.36")
    assert table.long_term_care_rate == Decimal("1.00")
    assert table.parental_rate == Decimal("0.10")
    assert table.unemployment_rate == Decimal("0.14")
    assert table.compulsory_health_contribution == Decimal("39.36")
    assert table.general_allowance_monthly == Decimal("491.46")
    assert table.monthly_brackets[0].rate_percent == Decimal("16")
    assert table.monthly_brackets[-1].rate_percent == Decimal("50")


def test_missing_tax_file_raises(tmp_path: Path) -> None:
    missing = tmp_path / "missing.json"
    with pytest.raises(TaxDataError, match="not found"):
        load_tax_table(missing)


def test_gross_to_net_uses_contributions_allowance_and_tax() -> None:
    result = gross_to_net(Decimal("2000"))

    # 2000.00 gross: 23.10% contributions 462.00, OZP 39.36, allowance 491.46.
    # Tax base 1007.18; monthly tax 137.69 + 26% above 860.55 = 175.81.
    assert result.employee_contributions == Decimal("462.00")
    assert result.compulsory_health_contribution == Decimal("39.36")
    assert result.general_allowance == Decimal("491.46")
    assert result.taxable_base == Decimal("1007.18")
    assert result.income_tax == Decimal("175.81")
    assert result.net == Decimal("1322.83")


def test_increased_general_allowance_applies_below_the_monthly_limit() -> None:
    result = gross_to_net(Decimal("1500"))

    # 491.46 + (1844.10 - 1.17259 * 1500) = 576.675 -> 576.68
    assert result.general_allowance == Decimal("576.68")
    assert result.gross == Decimal("1500.00")
    assert result.net < result.gross


def test_zero_gross_has_zero_net() -> None:
    result = gross_to_net(Decimal("0"))

    assert result.net == Decimal("0.00")
    assert result.income_tax == Decimal("0.00")
    assert result.compulsory_health_contribution == Decimal("0.00")


def test_negative_amounts_are_rejected() -> None:
    with pytest.raises(ValueError, match="gross"):
        gross_to_net(Decimal("-1"))
    with pytest.raises(ValueError, match="required net"):
        net_to_gross(Decimal("-1"))


@pytest.mark.parametrize(
    ("gross", "expected_net"),
    [
        # Published 2027 calculator examples for a resident, main employer,
        # general allowance only, OZP included:
        # https://moj-racun.si/kalkulator-place
        # https://izracunplace.si/
        # Tolerance is 0.02 EUR for per-item rounding differences.
        (Decimal("1600.00"), Decimal("1079.11")),
        (Decimal("2000.00"), Decimal("1322.83")),
        (Decimal("2500.00"), Decimal("1607.36")),
        (Decimal("4000.00"), Decimal("2459.96")),
        (Decimal("5000.00"), Decimal("2975.19")),
    ],
)
def test_gross_to_net_matches_published_examples(
    gross: Decimal, expected_net: Decimal
) -> None:
    result = gross_to_net(gross)
    assert abs(result.net - expected_net) <= Decimal("0.02")


@pytest.mark.parametrize(
    "gross",
    [
        Decimal("1600.00"),
        Decimal("2000.00"),
        Decimal("2500.00"),
        Decimal("4000.00"),
    ],
)
def test_net_to_gross_round_trip(gross: Decimal) -> None:
    net = gross_to_net(gross).net
    estimated_gross = net_to_gross(net)
    recovered = gross_to_net(estimated_gross).net

    assert recovered >= net
    assert abs(recovered - net) <= Decimal("0.02")
    assert abs(estimated_gross - gross) <= Decimal("0.05")


@pytest.mark.parametrize(
    ("required_net", "published_gross"),
    [
        # Inverse of the published 2027 examples above, same sources.
        (Decimal("1079.11"), Decimal("1600.00")),
        (Decimal("1322.83"), Decimal("2000.00")),
        (Decimal("1607.36"), Decimal("2500.00")),
        (Decimal("2459.96"), Decimal("4000.00")),
    ],
)
def test_net_to_gross_matches_published_examples(
    required_net: Decimal, published_gross: Decimal
) -> None:
    estimated = net_to_gross(required_net)
    assert abs(estimated - published_gross) <= Decimal("1.00")
    assert gross_to_net(estimated).net >= required_net
