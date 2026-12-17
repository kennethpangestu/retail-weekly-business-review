# Tableau dashboard spec

The published dashboard is on
[Tableau Public](https://public.tableau.com/app/profile/kenneth.pangestu/viz/RetailWeeklyBusinessReview/Dashboard1).
It follows this spec with a few changes: a scorecard table instead of KPI tiles, a core vs large-order
sales chart in place of the country view, and a 13-week revenue bridge.

Build this in Tableau Public from the two extracts in this folder (both are created by `make all`).

| File | Grain | Use |
|---|---|---|
| `tableau_weekly_metrics.csv` | one row per complete ISO week | KPI tiles, trends, YoY |
| `tableau_country_week.csv` | one row per week and country | country map and table |

## Layout (one page, 1200 x 900)

1. **Header**: title "Weekly Business Review", a week selector (parameter on `week_label`, default the
   latest week), and the week's dates.
2. **KPI tiles (one row)**: Net sales, Core sales, Orders, AOV, Active customers, Cancellation rate.
   Each tile shows the value, YoY change (`net_sales_yoy` etc.) and a green/red arrow. Rates show the
   change in percentage points.
3. **Trend (left, two thirds)**: weekly net sales for the selected year and the prior year on the same
   ISO-week axis, with core sales as a dashed line. Mark the selected week.
4. **Revenue bridge (right, one third)**: waterfall of last year's net sales, volume, basket size,
   price/mix, cancellations, this year's net sales. Use the numbers in
   `reports/headline_metrics.json` (`bridge_yoy_week`) or rebuild them as calculated fields.
5. **Customers (bottom left)**: stacked bars of retained vs new or reactivated customers by week.
6. **Countries (bottom right)**: map or bar chart of net sales by country for the selected week, with
   YoY. The UK is about 85% of sales, so show "International only" as a filter option.

## Calculated fields

- `Selected week` = `[week_label] = [Week parameter]`
- `YoY net sales` = `[net_sales_yoy]` (already in the extract), formatted `+0.0%`
- `Large-order share` = `[large_order_sales] / [gross_sales]`

## Notes

- Hide short weeks (`is_short_week = 1`) from the trend's YoY labels, or mark them, because Easter and
  Christmas fall in different weeks each year.
- `new_reactivated_customers_ly` is blank where last year's week did not have 39 weeks of history; show
  "n/a" rather than zero.
