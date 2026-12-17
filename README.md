# Retail Weekly Business Review

A weekly business review (WBR) for a real UK online gift retailer: a SQL metrics pipeline, an Excel report
automated with VBA, a revenue bridge that explains what moved sales, and a one-page written review with
watch items.

Built on two years of real transactions (1,067,371 invoice lines, December 2009 to December 2011) from the
[UCI Online Retail II dataset](https://archive.ics.uci.edu/dataset/502/online+retail+ii).

**Interactive dashboard:** [Retail Weekly Business Review on Tableau Public](https://public.tableau.com/app/profile/kenneth.pangestu/viz/RetailWeeklyBusinessReview/Dashboard1)

| Deliverable | Where |
|---|---|
| Interactive WBR dashboard | [Tableau Public](https://public.tableau.com/app/profile/kenneth.pangestu/viz/RetailWeeklyBusinessReview/Dashboard1) |
| Written WBR for week 48 of 2011 | [`reports/wbr_2011-W48.md`](reports/wbr_2011-W48.md) |
| Excel report (pick a week, everything updates) | [`outputs/WBR_report.xlsx`](outputs/WBR_report.xlsx) |
| VBA macros: refresh, status flags, alerts, commentary, pivot, PDF | [`excel/WBR_Macros.bas`](excel/WBR_Macros.bas) |
| SQL metrics (star schema, WoW / YoY, top movers, cohorts) | [`sql/`](sql/) |
| Requirements, metric definitions, decisions log | [`docs/`](docs/) |
| Tableau extracts and dashboard spec | [`dashboards/`](dashboards/) |

## Findings: week 48 of 2011 (28 Nov to 4 Dec)

- **Net sales were £306.1K, down 0.9% YoY, but the underlying business grew.** Orders of £5K or more brought in
  £29.6K vs £55.6K a year earlier. Without them, core sales grew 6.9%.
- **More customers, smaller baskets.** Active customers rose 10.5% and orders 1.7%, while average order value
  fell 4.1%.
- **The last 13 weeks are up 4.7% YoY (£3.54M).** Orders fell 3.9%, but bigger baskets (+£138K) and higher
  prices or a richer mix (+£150K) more than made up for it.
- **A first-cut metric was wrong, and the WBR uses a fixed one.** Counting "first order in the data" showed new
  customers down 37%. That drop came from where the data starts, not from the business. On a like-for-like
  39-week lookback, new or reactivated customers were flat (993 vs 972). See
  [decision 7](docs/decisions.md#7-new-or-reactivated-customers-use-a-39-week-lookback).

![Weekly net sales](reports/figures/weekly_net_sales.png)

![Revenue bridge](reports/figures/revenue_bridge_13w.png)

Large orders are 0.7% of orders but 15% of sales, and their share swings from week to week. That is why the
report shows core sales next to net sales:

![Large-order share](reports/figures/large_order_share.png)

## How it works

```
raw CSV (1.07M lines)
  -> clean.py      classify every line: sale, cancellation, postage/fees, adjustment, zero price, stock write-off
  -> load.py       SQLite star schema: fact_sales_line + dim_week, dim_customer, dim_product, dim_country
  -> sql/          weekly metrics view with WoW and YoY (same ISO week, 364 days earlier), top movers, cohorts
  -> quality.py    19 checks: every raw row accounted for, weekly totals reconcile to the penny, keys valid
  -> metrics.py    CSV extracts + headline_metrics.json (revenue bridge, 13-week view, movers)
  -> excel_report.py, charts.py, memo.py   Excel report, charts and the written WBR, all from the same numbers
```

The revenue bridge splits the change in net sales into **order volume, basket size, price and mix, and
cancellations**, and the code checks that the parts add up exactly to the total
([`src/wbr/bridge.py`](src/wbr/bridge.py)).

## Excel report and VBA

`outputs/WBR_report.xlsx` works without macros. Pick a week in the yellow cell on the **WBR** sheet and every
number, comparison and the 13-week chart updates through `INDEX`/`MATCH` formulas. YoY cells turn green or
red depending on whether higher or lower is better for that metric.

The VBA module adds the weekly routine. To set it up once: open the workbook, press Alt+F11 (Option+F11 on a
Mac), choose File > Import File, pick `excel/WBR_Macros.bas`, and save as `outputs/WBR_report.xlsm`. Then run
`RunWeeklyBusinessReview`, which:

1. reloads `weekly_metrics.csv` and `country_week.csv` from the same folder,
2. moves the report to the latest week,
3. marks each metric On track / Watch / Off track against the thresholds on the **Settings** sheet and logs
   alerts to the **Alerts** sheet,
4. writes a short commentary under the table,
5. rebuilds a pivot table of net sales by country and year,
6. saves the report page as `WBR_<week>.pdf`.

Steps 1 to 4 are tested automatically: `tools/check_vba.py` runs the module in LibreOffice's Excel-compatible
VBA mode, locally and in CI. The pivot and PDF steps use Excel features LibreOffice does not have, so they
are checked by running the macro in Excel itself.

## Run it

```bash
make install          # pandas, openpyxl, matplotlib, pytest
make all              # download the data, build the database, run checks, write every output
make all WEEK=2011-W46   # the same for another week
make test             # unit tests and an end-to-end run on a 2% sample of the real data
```

The raw data and the SQLite database are not committed (`data/` is rebuilt by `make all`). `tests/fixtures/`
holds a 2% sample of real invoices so the tests and CI run without the download.

## Project structure

```
src/wbr/        pipeline code (download, clean, load, quality, metrics, bridge, charts, excel_report, memo, definitions)
sql/            schema and metric views
excel/          VBA module
outputs/        Excel report and CSV extracts
reports/        written WBR, headline_metrics.json, charts
dashboards/     Tableau extracts and dashboard spec
docs/           requirements, metric definitions, decisions log
tests/          pytest suite and the 2% data sample
tools/          VBA check in LibreOffice
```

## Data

Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository.
https://doi.org/10.24432/C5CG6D. Licensed under CC BY 4.0. The shop sells gift and home products, mostly to
wholesale customers, in 43 countries (85% of sales in the UK). Amounts are in GBP.

The code in this repository is MIT licensed.
