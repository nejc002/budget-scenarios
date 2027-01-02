"""Render a plain-text comparison table."""

from __future__ import annotations

from decimal import Decimal

from budget_scenarios.calc import ScenarioResult
from budget_scenarios.config import COST_CATEGORIES

CATEGORY_LABELS = {
    "rent": "Rent",
    "car": "Car",
    "food": "Food",
    "utilities": "Utilities",
    "subscriptions": "Subscriptions",
    "other": "Other",
}


def format_comparison(
    results: tuple[ScenarioResult, ...],
    currency: str,
    *,
    estimated_gross: tuple[Decimal, ...] | None = None,
) -> str:
    headers = ["Category", *[result.name for result in results]]
    rows: list[list[str]] = []

    for category in COST_CATEGORIES:
        rows.append(
            [
                CATEGORY_LABELS[category],
                *[_format_amount(result.monthly_costs[category]) for result in results],
            ]
        )

    rows.append(
        [
            "Yearly (monthly)",
            *[_format_amount(result.yearly_as_monthly) for result in results],
        ]
    )
    rows.append(
        [
            "Monthly costs",
            *[_format_amount(result.total_monthly_costs) for result in results],
        ]
    )
    rows.append(
        [
            "Savings target",
            *[_format_amount(result.savings_target) for result in results],
        ]
    )
    rows.append(
        [
            "Required net income",
            *[_format_amount(result.required_net_income) for result in results],
        ]
    )
    if estimated_gross is not None:
        if len(estimated_gross) != len(results):
            raise ValueError("estimated gross amounts must match the scenario count")
        rows.append(
            [
                "Estimated gross salary",
                *[_format_amount(amount) for amount in estimated_gross],
            ]
        )

    widths = [
        max(len(headers[index]), *(len(row[index]) for row in rows))
        for index in range(len(headers))
    ]
    lines = [
        f"Monthly comparison ({currency})",
        "",
        _format_row(headers, widths, numeric_from=1),
        _format_rule(widths),
    ]
    for row in rows:
        if row[0] in {"Monthly costs", "Required net income"}:
            lines.append(_format_rule(widths))
        lines.append(_format_row(row, widths, numeric_from=1))
    if estimated_gross is not None:
        lines.append("")
        lines.append(
            "Estimated gross salary is a monthly Slovenia approximation "
            "for a resident employee of a main employer."
        )
        lines.append(
            "It uses 2027 employee contributions, OZP, income tax, and the "
            "general allowance only."
        )
    return "\n".join(lines) + "\n"


def _format_amount(value: Decimal) -> str:
    return f"{value:.2f}"


def _format_row(cells: list[str], widths: list[int], *, numeric_from: int) -> str:
    rendered = []
    for index, cell in enumerate(cells):
        if index >= numeric_from:
            rendered.append(cell.rjust(widths[index]))
        else:
            rendered.append(cell.ljust(widths[index]))
    return "  ".join(rendered)


def _format_rule(widths: list[int]) -> str:
    return "  ".join("-" * width for width in widths)
