"""Metric dictionary: one place that defines every WBR metric.

Used to build docs/metric_definitions.md and the Definitions sheet of the Excel
report, so the two can never disagree.

kind:   "money" | "count" | "ratio" (a number like AOV) | "rate" (a share, shown in %)
better: "higher" | "lower" | "neutral"
role:   "output" (what happened) or "input" (a driver the business can act on)
"""

METRICS = [
    {"field": "net_sales", "label": "Net sales", "kind": "money", "better": "higher", "role": "output",
     "definition": "Merchandise sales minus cancellations in the week.",
     "formula": "gross_sales - cancelled_value"},
    {"field": "core_sales", "label": "Core sales (excl. large orders)", "kind": "money", "better": "higher", "role": "output",
     "definition": "Gross sales from orders under 5,000 GBP. Strips out lumpy wholesale-size orders so the trend is easier to read.",
     "formula": "gross_sales - large_order_sales"},
    {"field": "orders", "label": "Orders", "kind": "count", "better": "higher", "role": "input",
     "definition": "Distinct invoices with at least one merchandise sale line.",
     "formula": "COUNT(DISTINCT invoice) over sale lines"},
    {"field": "aov", "label": "Average order value", "kind": "ratio", "better": "higher", "role": "input",
     "definition": "Gross sales per order, before cancellations.",
     "formula": "gross_sales / orders"},
    {"field": "units_per_order", "label": "Units per order", "kind": "ratio", "better": "higher", "role": "input",
     "definition": "Items per order (basket size).",
     "formula": "units / orders"},
    {"field": "avg_unit_price", "label": "Average unit price", "kind": "ratio", "better": "neutral", "role": "input",
     "definition": "Gross sales per unit sold. Moves with price changes and with product mix.",
     "formula": "gross_sales / units"},
    {"field": "active_customers", "label": "Active customers", "kind": "count", "better": "higher", "role": "input",
     "definition": "Distinct identified customers who placed an order in the week. Guest orders (no customer ID) are excluded.",
     "formula": "COUNT(DISTINCT customer_id) over sale lines"},
    {"field": "new_reactivated_customers", "label": "New or reactivated customers", "kind": "count", "better": "higher", "role": "input",
     "definition": "Active customers with no order in the previous 39 weeks. YoY is shown only when last year's week also had 39 weeks of history.",
     "formula": "active customers whose previous order week is more than 273 days earlier, or who have none"},
    {"field": "retained_customers", "label": "Retained customers", "kind": "count", "better": "higher", "role": "input",
     "definition": "Active customers who also ordered within the previous 39 weeks.",
     "formula": "active_customers - new_reactivated_customers"},
    {"field": "cancel_rate", "label": "Cancellation rate", "kind": "rate", "better": "lower", "role": "input",
     "definition": "Value of cancelled merchandise as a share of gross sales. Changes are shown in percentage points.",
     "formula": "cancelled_value / gross_sales"},
    {"field": "international_share", "label": "International share of sales", "kind": "rate", "better": "neutral", "role": "input",
     "definition": "Share of gross sales shipped to customers outside the United Kingdom.",
     "formula": "international_sales / gross_sales"},
    {"field": "large_order_share", "label": "Large-order share of sales", "kind": "rate", "better": "neutral", "role": "input",
     "definition": "Share of gross sales from orders of 5,000 GBP or more.",
     "formula": "large_order_sales / gross_sales"},
]

# Alert thresholds used by the Excel Settings sheet and the VBA status flags.
# For "higher is better" metrics the thresholds are YoY % changes; for rates
# they are YoY changes in percentage points (positive = worse when better="lower").
THRESHOLDS = {
    "net_sales": {"watch": 0.00, "off": -0.05},
    "core_sales": {"watch": 0.00, "off": -0.05},
    "orders": {"watch": 0.00, "off": -0.05},
    "aov": {"watch": -0.02, "off": -0.05},
    "units_per_order": {"watch": -0.02, "off": -0.05},
    "active_customers": {"watch": 0.00, "off": -0.05},
    "new_reactivated_customers": {"watch": -0.05, "off": -0.15},
    "retained_customers": {"watch": 0.00, "off": -0.05},
    "cancel_rate": {"watch": 0.5, "off": 1.0},
}


def markdown_table() -> str:
    rows = ["| Metric | Field | Role | Better | Definition | Formula |",
            "|---|---|---|---|---|---|"]
    for m in METRICS:
        rows.append(f"| {m['label']} | `{m['field']}` | {m['role']} | {m['better']} | "
                    f"{m['definition']} | `{m['formula']}` |")
    return "\n".join(rows)


def write_docs() -> None:
    from wbr import ROOT

    text = ("# Metric definitions\n\n"
            "Generated from `src/wbr/definitions.py` (run `python -m wbr.definitions`). "
            "Output metrics say what happened; input metrics are the drivers the business can act on.\n\n"
            + markdown_table() + "\n\n"
            "Large orders are orders of 5,000 GBP or more. Rates are compared in percentage points. "
            "YoY always compares the same ISO week one year (364 days) earlier.\n")
    (ROOT / "docs" / "metric_definitions.md").write_text(text)


if __name__ == "__main__":
    write_docs()
