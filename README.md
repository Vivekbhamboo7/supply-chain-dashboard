# Supply Chain Management Analytical Dashboard

[![tests](https://github.com/Vivekbhamboo7/supply-chain-dashboard/actions/workflows/tests.yml/badge.svg)](https://github.com/Vivekbhamboo7/supply-chain-dashboard/actions/workflows/tests.yml)

An analytical dashboard over supply-chain data — sales, inventory,
product availability, revenue, shipping times and supplier performance —
built with **Python (standard library only) + SQLite**, generating a
single self-contained HTML dashboard.

> **Honest history:** this was originally a college project built with
> Python and Power BI. The original code and Power BI files were not
> retained, so this repository is a **fresh rebuild from December 2026**
> that recreates the same analysis with Python + SQLite + an HTML
> dashboard. No Power BI (.pbix) files exist in this repo; the mapping
> table below shows how each Power BI concept is reproduced here.

All data is **fictional sample data**, generated deterministically from a
fixed seed (`python -m supply_chain_dashboard generate`).

## What it shows

- **KPI cards** — total revenue, orders, units sold, average delivery
  days, on-time delivery %, stock-outs, inventory turnover, return rate
- **Revenue trends** — by month, product category and region (bar charts)
- **Top products** by revenue and units
- **Supplier scorecard** — orders, revenue, average lead time, on-time %,
  defect rate per supplier
- **Low-stock alerts** — warehouse rows below reorder level, worst
  shortfall first

With the committed sample data (240 orders, Jan–Nov 2025): revenue
₹46,26,348 across 221 non-returned orders, 79.6% on-time delivery,
7 stock-outs and a 7.9% return rate.

## Dashboard preview

Running the build produces `dashboard.html`: a green header, a row of
eight KPI cards, three revenue bar charts (month / category / region),
then tables for top products, the supplier scorecard and low-stock
alerts. It is one HTML file with inline CSS and Python-generated bar
charts — no JavaScript libraries, nothing to install, open it in any
browser.

## How to run

```bash
# Regenerate the fictional sample CSVs (deterministic)
python3 -m supply_chain_dashboard generate

# Print the KPI report in the terminal
python3 -m supply_chain_dashboard report

# Export all low-stock alerts to low_stock_alerts.csv, largest shortfall first
# Use --out PATH to choose a different file.
python3 -m supply_chain_dashboard alerts

# Build dashboard.html
python3 -m supply_chain_dashboard build

# Run the tests
python3 -m unittest discover -s tests -v
```

Requires Python 3.10+. No external dependencies.

## Project structure

```
data/                 fictional sample CSVs (orders, inventory,
                      products, suppliers, shipments)
sql/queries.sql       the analytical SQL behind every chart/KPI
supply_chain_dashboard/
  generate_data.py    deterministic sample-data generator
  analytics.py        CSV -> SQLite, KPIs, breakdowns, scorecard, alerts
  dashboard.py        self-contained HTML dashboard generation
  cli.py              generate / build / report commands
tests/                unit tests (KPI math, scorecard, alerts, HTML)
```

## Power BI concept mapping

| Original Power BI piece | Rebuild equivalent |
|---|---|
| Imported tables / data model | CSVs loaded into SQLite (`analytics.load_db`) |
| DAX measures (revenue, on-time %) | SQL aggregates in `sql/queries.sql` |
| Card visuals | KPI cards in `dashboard.html` |
| Bar/column charts | Python-generated CSS bar charts |
| Matrix / table visuals | HTML tables (scorecard, alerts) |
| Slicers (region, category) | Grouped queries; filters are a roadmap item |
| Refresh | Re-run `generate` + `build` |

## Roadmap

- [ ] Interactive filters (region/category) in the HTML dashboard
- [ ] Demand forecast per product (moving average) with reorder suggestions
- [ ] Carrier performance view alongside the supplier scorecard
- [ ] Export KPI summary to CSV for spreadsheet use

## Licence

MIT — see [LICENSE](LICENSE).
