"""Data quality checks. Each check returns (name, passed, detail).

Run after the load step:
    python -m wbr.quality
"""

from __future__ import annotations

import json
import sqlite3
import sys

from wbr import DB_PATH, DEFAULT_RAW_CSV, OUTPUTS, RAW_CSV


def _one(con: sqlite3.Connection, sql: str):
    return con.execute(sql).fetchone()[0]


def run_checks(con: sqlite3.Connection, cleaning_log: list[dict] | None = None,
               expected_raw_rows: int | None = None) -> list[tuple[str, bool, str]]:
    checks: list[tuple[str, bool, str]] = []

    def add(name, passed, detail=""):
        checks.append((name, bool(passed), str(detail)))

    if cleaning_log:
        steps = {r["step"]: r["rows"] for r in cleaning_log}
        raw = steps["raw rows"]
        if expected_raw_rows is not None:
            add("raw file has the expected row count", raw == expected_raw_rows, f"{raw:,} rows")
        typed = sum(v for k, v in steps.items() if k.startswith("line_type = "))
        dups = steps["dropped exact duplicate rows"]
        add("every raw row is either a duplicate or classified", raw == dups + typed,
            f"{raw:,} = {dups:,} duplicates + {typed:,} classified")
        kept = steps["rows kept for metrics (sales + cancellations)"]
        fact_rows = _one(con, "SELECT COUNT(*) FROM fact_sales_line")
        add("fact table holds every kept row", fact_rows == kept, f"{fact_rows:,} rows")

    add("sale lines have positive quantity and price",
        _one(con, "SELECT COUNT(*) FROM fact_sales_line WHERE line_type='sale' "
                  "AND (quantity <= 0 OR unit_price <= 0)") == 0)
    add("cancellation lines have negative quantity",
        _one(con, "SELECT COUNT(*) FROM fact_sales_line WHERE line_type='cancellation' "
                  "AND quantity >= 0") == 0)
    add("line value equals quantity x price (to the penny)",
        _one(con, "SELECT COUNT(*) FROM fact_sales_line "
                  "WHERE ABS(line_value - ROUND(quantity * unit_price, 2)) > 0.005") == 0)
    add("every fact week exists in dim_week",
        _one(con, "SELECT COUNT(*) FROM fact_sales_line f LEFT JOIN dim_week w "
                  "USING (week_start) WHERE w.week_start IS NULL") == 0)
    add("every identified customer exists in dim_customer",
        _one(con, "SELECT COUNT(*) FROM fact_sales_line f LEFT JOIN dim_customer c "
                  "USING (customer_id) WHERE f.customer_id IS NOT NULL "
                  "AND f.line_type='sale' AND c.customer_id IS NULL") == 0)
    add("every stock code exists in dim_product",
        _one(con, "SELECT COUNT(*) FROM fact_sales_line f LEFT JOIN dim_product p "
                  "USING (stock_code) WHERE p.stock_code IS NULL") == 0)
    add("week_start is always a Monday",
        _one(con, "SELECT COUNT(*) FROM dim_week WHERE strftime('%w', week_start) <> '1'") == 0)
    add("weeks are contiguous (no gaps)",
        _one(con, "SELECT COUNT(*) FROM (SELECT week_start, LAG(week_start) OVER "
                  "(ORDER BY week_start) AS prev FROM dim_week) "
                  "WHERE prev IS NOT NULL AND julianday(week_start) - julianday(prev) <> 7") == 0)

    fact_net = _one(con, "SELECT ROUND(SUM(line_value), 2) FROM fact_sales_line")
    view_net = _one(con, "SELECT ROUND(SUM(net_sales), 2) FROM v_weekly_metrics")
    add("weekly net sales add up to the fact table", abs(fact_net - view_net) < 0.05,
        f"fact {fact_net:,.2f} vs weekly {view_net:,.2f}")

    n_cust = _one(con, "SELECT COUNT(*) FROM dim_customer")
    n_first = _one(con, "SELECT SUM(first_time_customers) FROM v_weekly_metrics")
    add("each customer has exactly one first-order week", n_cust == n_first,
        f"{n_cust:,} customers, {n_first:,} first-order counts")
    add("new/reactivated + retained = active customers",
        _one(con, "SELECT COUNT(*) FROM v_weekly_metrics WHERE new_reactivated_customers "
                  "+ retained_customers <> active_customers") == 0)
    add("first-time customers are a subset of new/reactivated",
        _one(con, "SELECT COUNT(*) FROM v_weekly_metrics "
                  "WHERE first_time_customers > new_reactivated_customers") == 0)
    add("customer-type sales add up to gross sales",
        _one(con, "SELECT COUNT(*) FROM v_weekly_metrics WHERE ABS(new_reactivated_sales "
                  "+ retained_sales + guest_sales - gross_sales) > 0.05") == 0)
    add("core + large-order sales = gross sales",
        _one(con, "SELECT COUNT(*) FROM v_weekly_metrics "
                  "WHERE ABS(core_sales + large_order_sales - gross_sales) > 0.05") == 0)
    add("every complete week has orders",
        _one(con, "SELECT COUNT(*) FROM v_weekly_metrics WHERE is_complete = 1 "
                  "AND is_short_week = 0 AND orders = 0") == 0)
    add("cancelled value is never negative",
        _one(con, "SELECT COUNT(*) FROM v_weekly_metrics WHERE cancelled_value < 0") == 0)
    return checks


def main() -> None:
    log_path = OUTPUTS / "cleaning_log.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else None
    con = sqlite3.connect(DB_PATH)
    expected = 1_067_371 if RAW_CSV == DEFAULT_RAW_CSV else None  # full UCI file
    checks = run_checks(con, log, expected_raw_rows=expected)
    width = max(len(c[0]) for c in checks)
    for name, passed, detail in checks:
        print(f"{'PASS' if passed else 'FAIL'}  {name:<{width}}  {detail}")
    failed = [c for c in checks if not c[1]]
    (OUTPUTS / "quality_report.json").write_text(json.dumps(
        [{"check": n, "passed": p, "detail": d} for n, p, d in checks], indent=2))
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
