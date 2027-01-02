# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `--gross` on `compare` estimates Slovenian gross salary from required net
  using 2027 employee contributions, OZP, income-tax brackets, and the
  general allowance (`data/si_tax_2027.json`)
- Car cost model: loan or leasing annuity, cash depreciation, insurance,
  registration, fuel or electricity, and maintenance, loaded from a
  `[scenarios.car]` table
- Example comparison of an EV (Tesla Model 3 sample inputs) versus no car
- TOML scenario files with monthly costs, optional yearly items, and a savings target
- Calculation of monthly costs and required net income per scenario
- `budget-scenarios compare` command that prints a plain-text comparison table
- Example scenarios in `examples/scenarios.toml`
- pytest suite and GitHub Actions CI for tests and ruff
