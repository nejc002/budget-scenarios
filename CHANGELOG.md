# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- TOML scenario files with monthly costs, optional yearly items, and a savings target
- Calculation of monthly costs and required net income per scenario
- `budget-scenarios compare` command that prints a plain-text comparison table
- Example scenarios in `examples/scenarios.toml`
- pytest suite and GitHub Actions CI for tests and ruff
