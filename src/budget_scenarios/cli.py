"""Command-line interface for comparing budget scenarios."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from budget_scenarios.calc import evaluate_file
from budget_scenarios.config import ConfigError, load_scenarios
from budget_scenarios.si_tax import TaxDataError, net_to_gross
from budget_scenarios.table import format_comparison


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="budget-scenarios",
        description=(
            "Compare monthly net income needed for rent, car, and cost scenarios."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    compare = subparsers.add_parser(
        "compare",
        help="print a side-by-side comparison of scenarios in a TOML file",
    )
    compare.add_argument(
        "scenario_file",
        help="path to a TOML file with one or more [[scenarios]] tables",
    )
    compare.add_argument(
        "--gross",
        action="store_true",
        help=(
            "also estimate Slovenian gross salary from required net "
            "(monthly approximation)"
        ),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "compare":
        return _compare(args.scenario_file, estimate_gross=args.gross)

    parser.error(f"unknown command: {args.command}")
    return 2


def _compare(scenario_file: str, *, estimate_gross: bool = False) -> int:
    try:
        loaded = load_scenarios(scenario_file)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    results = evaluate_file(loaded)
    estimated_gross = None
    if estimate_gross:
        try:
            estimated_gross = tuple(
                net_to_gross(result.required_net_income) for result in results
            )
        except (TaxDataError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    sys.stdout.write(
        format_comparison(
            results, loaded.currency, estimated_gross=estimated_gross
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
