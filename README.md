# budget-scenarios

Answer **how much monthly net income do I need?** for one or more living-cost
scenarios, then compare them side by side.

Each scenario lists monthly costs (rent, car, food, utilities, subscriptions,
other) and a savings target. The tool sums the costs, converts yearly items to
a monthly amount, and reports the net income required to cover costs plus
savings. Amounts are in EUR. With `--gross`, it also estimates the Slovenian
gross salary needed for that net.

## Install

Python 3.11 or newer is required. The package uses only the standard library
at runtime (`tomllib` reads the scenario file).

```bash
python -m pip install -e .
```

## Usage

```bash
budget-scenarios compare examples/scenarios.toml
budget-scenarios compare --gross examples/scenarios.toml
```

Example output:

```
Monthly comparison (EUR)

Category             Shared flat, no car  Own flat, no car  Own flat, Tesla Model 3
-------------------  -------------------  ----------------  -----------------------
Rent                              300.00            800.00                   800.00
Car                                 0.00              0.00                   836.07
Food                              280.00            280.00                   280.00
Utilities                          90.00            140.00                   140.00
Subscriptions                      25.00             40.00                    40.00
Other                              60.00             80.00                    80.00
Yearly (monthly)                    0.00              0.00                     0.00
-------------------  -------------------  ----------------  -----------------------
Monthly costs                     755.00           1340.00                  2176.07
Savings target                    200.00            148.89                   241.79
-------------------  -------------------  ----------------  -----------------------
Required net income               955.00           1488.89                  2417.86
```

You can also run `python -m budget_scenarios compare examples/scenarios.toml`.

`--gross` adds an **Estimated gross salary** row. That figure is an estimate
for a resident employee of a main employer in Slovenia. It applies 2027
employee social contributions (pension, health, long-term care, parental
protection, unemployment), the compulsory health contribution (OZP),
progressive income tax, and the general allowance (splošna olajšava),
including the increased allowance for lower monthly gross. Rates and brackets
live in [`data/si_tax_2027.json`](data/si_tax_2027.json), with source links
and the tax year.

The estimate is a monthly approximation. It does not include other
allowances (children, disability, age, student, voluntary pension), bonuses,
reimbursements, the minimum contribution base, or the annual tax
reconciliation. OZP in the data file is 39.36 EUR for payroll months through
February 2027; the March 2027 amount is set later. Treat the gross figure as
a planning aid, not a payslip.

## Scenario file

Scenarios live in a TOML file. See [`examples/scenarios.toml`](examples/scenarios.toml).

```toml
currency = "EUR"

[[scenarios]]
name = "Shared flat, no car"
rent = 300
car = 0
food = 280
utilities = 90
subscriptions = 25
other = 60
savings = 200

[[scenarios]]
name = "Own flat, Tesla Model 3"
rent = 800
food = 280
utilities = 140
subscriptions = 40
other = 80
savings_percent = 10

[scenarios.car]
purchase = "loan"
principal = 36000
annual_rate = 4.8
months = 60
insurance_yearly = 720
registration_yearly = 180
km_per_month = 1200
kwh_per_100km = 15
eur_per_kwh = 0.25
maintenance_yearly = 480
```

Rules:

- Missing cost categories default to `0`.
- Set exactly one of `savings` (fixed EUR per month) or `savings_percent`
  (percent of required net income, less than 100).
- Items under `[scenarios.yearly]` are summed and divided by 12.
- A percent savings target `p` means required net = monthly costs / (1 - p/100).
- Amounts are rounded to cents (half up).
- `car` may be a monthly EUR amount, or a `[scenarios.car]` table (see below).

## Car cost model

A `[scenarios.car]` table turns purchase, energy, and yearly running costs
into the monthly **Car** amount in the comparison. Use your own figures;
the values in the example file are sample inputs only.

Purchase is one of:

- `purchase = "loan"` or `"leasing"`: `principal`, `annual_rate` (yearly
  percent, so `4.8` means 4.8%), and `months`. The monthly payment is the
  standard annuity. A `0` rate splits the principal evenly across the term.
- `purchase = "cash"`: `price`, `residual`, and `months`. Monthly cost is
  straight-line depreciation `(price - residual) / months`.

Running costs:

- `insurance_yearly`, `registration_yearly`, and `maintenance_yearly` are
  divided by 12.
- `km_per_month` plus **either** fuel (`litres_per_100km`, `eur_per_litre`)
  **or** electricity (`kwh_per_100km`, `eur_per_kwh`). Fuel and electricity
  cannot both be set.

A petrol or diesel car uses the same table with fuel keys instead of
electricity keys. Negative or missing car inputs are rejected.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check .
pytest
```

## License

MIT. See [LICENSE](LICENSE).
