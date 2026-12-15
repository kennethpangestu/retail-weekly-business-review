# Metric definitions

Generated from `src/wbr/definitions.py` (run `python -m wbr.definitions`). Output metrics say what happened; input metrics are the drivers the business can act on.

| Metric | Field | Role | Better | Definition | Formula |
|---|---|---|---|---|---|
| Net sales | `net_sales` | output | higher | Merchandise sales minus cancellations in the week. | `gross_sales - cancelled_value` |
| Core sales (excl. large orders) | `core_sales` | output | higher | Gross sales from orders under 5,000 GBP. Strips out lumpy wholesale-size orders so the trend is easier to read. | `gross_sales - large_order_sales` |
| Orders | `orders` | input | higher | Distinct invoices with at least one merchandise sale line. | `COUNT(DISTINCT invoice) over sale lines` |
| Average order value | `aov` | input | higher | Gross sales per order, before cancellations. | `gross_sales / orders` |
| Units per order | `units_per_order` | input | higher | Items per order (basket size). | `units / orders` |
| Average unit price | `avg_unit_price` | input | neutral | Gross sales per unit sold. Moves with price changes and with product mix. | `gross_sales / units` |
| Active customers | `active_customers` | input | higher | Distinct identified customers who placed an order in the week. Guest orders (no customer ID) are excluded. | `COUNT(DISTINCT customer_id) over sale lines` |
| New or reactivated customers | `new_reactivated_customers` | input | higher | Active customers with no order in the previous 39 weeks. YoY is shown only when last year's week also had 39 weeks of history. | `active customers whose previous order week is more than 273 days earlier, or who have none` |
| Retained customers | `retained_customers` | input | higher | Active customers who also ordered within the previous 39 weeks. | `active_customers - new_reactivated_customers` |
| Cancellation rate | `cancel_rate` | input | lower | Value of cancelled merchandise as a share of gross sales. Changes are shown in percentage points. | `cancelled_value / gross_sales` |
| International share of sales | `international_share` | input | neutral | Share of gross sales shipped to customers outside the United Kingdom. | `international_sales / gross_sales` |
| Large-order share of sales | `large_order_share` | input | neutral | Share of gross sales from orders of 5,000 GBP or more. | `large_order_sales / gross_sales` |

Large orders are orders of 5,000 GBP or more. Rates are compared in percentage points. YoY always compares the same ISO week one year (364 days) earlier.
