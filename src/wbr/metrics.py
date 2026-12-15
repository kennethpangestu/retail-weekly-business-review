"""Export weekly metrics and compute the headline numbers for the WBR memo.

Usage:
    python -m wbr.metrics                 # latest complete week
    python -m wbr.metrics --week 2011-W46 # a specific ISO week
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import date, timedelta

import pandas as pd

from wbr import DASHBOARDS, DB_PATH, OUTPUTS, REPORTS, SQL_DIR
from wbr.bridge import Period, revenue_bridge

TRAILING_WEEKS = 13


def weekly(con: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql("SELECT * FROM v_weekly_wbr", con)


def pick_week(w: pd.DataFrame, label: str | None) -> pd.Series:
    complete = w[w["is_complete"] == 1]
    if label is None:
        return complete.iloc[-1]
    match = complete[complete["week_label"] == label]
    if match.empty:
        raise SystemExit(f"{label} is not a complete week in the data.")
    return match.iloc[0]


def period(rows: pd.DataFrame) -> Period:
    return Period(rows["gross_sales"].sum(), rows["cancelled_value"].sum(),
                  rows["orders"].sum(), rows["units"].sum())


def window(w: pd.DataFrame, end_week_start: str, n: int) -> pd.DataFrame:
    end = date.fromisoformat(end_week_start)
    starts = {(end - timedelta(weeks=i)).isoformat() for i in range(n)}
    rows = w[w["week_start"].isin(starts)]
    if len(rows) != n:
        raise ValueError(f"expected {n} weeks ending {end_week_start}, found {len(rows)}")
    return rows


def window_customer_split(con, first_week: str, last_week: str, lookback_days: int = 273) -> dict:
    """Distinct customers active in a window, split by whether they ordered in the
    `lookback_days` before the window started (same rule as the weekly metric)."""
    sql = """
        WITH active AS (
            SELECT DISTINCT customer_id FROM fact_sales_line
            WHERE line_type = 'sale' AND customer_id IS NOT NULL
              AND week_start BETWEEN :first AND :last
        ),
        seen_before AS (
            SELECT DISTINCT customer_id FROM fact_sales_line
            WHERE line_type = 'sale' AND customer_id IS NOT NULL
              AND invoice_date >= date(:first, '-' || :lb || ' days')
              AND invoice_date < :first
        )
        SELECT COUNT(*),
               SUM(CASE WHEN s.customer_id IS NULL THEN 1 ELSE 0 END),
               SUM(CASE WHEN s.customer_id IS NOT NULL THEN 1 ELSE 0 END)
        FROM active a LEFT JOIN seen_before s ON s.customer_id = a.customer_id
    """
    total, new_re, retained = con.execute(sql, {"first": first_week, "last": last_week,
                                                "lb": lookback_days}).fetchone()
    first_time = con.execute(
        "SELECT COUNT(*) FROM dim_customer WHERE first_order_week BETWEEN ? AND ?",
        (first_week, last_week)).fetchone()[0]
    return {"active": total, "new_reactivated": new_re, "retained": retained,
            "first_time_in_data": first_time}


def top_movers(con, week_start: str, n: int = 5) -> pd.DataFrame:
    sql = (SQL_DIR / "top_movers.sql").read_text()
    return pd.read_sql(sql, con, params={"week_start": week_start})


def pct(a, b):
    return None if not b else a / b - 1


def r(x, nd=4):
    return None if x is None or pd.isna(x) else round(float(x), nd)


def headline(con: sqlite3.Connection, w: pd.DataFrame, cw: pd.Series) -> dict:
    ws = cw["week_start"]
    ly_start = (date.fromisoformat(ws) - timedelta(days=364)).isoformat()
    ly = w[w["week_start"] == ly_start].iloc[0]
    prev = w[w["week_start"] == (date.fromisoformat(ws) - timedelta(days=7)).isoformat()].iloc[0]

    cur13 = window(w, ws, TRAILING_WEEKS)
    ly13 = window(w, ly_start, TRAILING_WEEKS)

    def block(row):
        return {k: r(row[k]) for k in [
            "net_sales", "gross_sales", "core_sales", "large_order_sales", "large_orders",
            "cancelled_value", "orders", "units", "aov", "units_per_order", "avg_unit_price",
            "active_customers", "new_reactivated_customers", "retained_customers",
            "first_time_customers", "cancel_rate", "international_share", "guest_share",
            "large_order_share", "trading_days"]}

    def sums(rows):
        keys = ["net_sales", "gross_sales", "core_sales", "large_order_sales", "orders",
                "cancelled_value", "new_reactivated_sales", "retained_sales", "guest_sales",
                "international_sales"]
        return {k: r(rows[k].sum(), 2) for k in keys}

    s13, l13 = sums(cur13), sums(ly13)
    movers = top_movers(con, ws)
    movers = movers[movers["stock_code"].notna()]
    up = movers[movers["change"] > 0].head(5)
    down = movers[movers["change"] < 0].head(5)

    out = {
        "report_week": {"label": cw["week_label"], "week_start": ws, "week_end": cw["week_end"]},
        "prior_week_label": prev["week_label"],
        "ly_week_label": ly["week_label"],
        "current": block(cw),
        "prior_week": block(prev),
        "last_year": block(ly),
        "wow": {"net_sales": r(pct(cw["net_sales"], prev["net_sales"])),
                "orders": r(pct(cw["orders"], prev["orders"])),
                "aov": r(pct(cw["aov"], prev["aov"])),
                "active_customers": r(pct(cw["active_customers"], prev["active_customers"])),
                "core_sales": r(pct(cw["core_sales"], prev["core_sales"]))},
        "yoy": {"net_sales": r(pct(cw["net_sales"], ly["net_sales"])),
                "core_sales": r(pct(cw["core_sales"], ly["core_sales"])),
                "orders": r(pct(cw["orders"], ly["orders"])),
                "aov": r(pct(cw["aov"], ly["aov"])),
                "active_customers": r(pct(cw["active_customers"], ly["active_customers"])),
                "new_reactivated_customers": r(pct(cw["new_reactivated_customers"],
                                                   ly["new_reactivated_customers"])),
                "cancel_rate_bps": r((cw["cancel_rate"] - ly["cancel_rate"]) * 10000, 1),
                "international_share_pts": r((cw["international_share"] - ly["international_share"]) * 100, 1)},
        "bridge_yoy_week": {k: r(v, 2) for k, v in revenue_bridge(period(ly.to_frame().T),
                                                                   period(cw.to_frame().T)).items()},
        "bridge_wow_week": {k: r(v, 2) for k, v in revenue_bridge(period(prev.to_frame().T),
                                                                   period(cw.to_frame().T)).items()},
        "trailing": {
            "weeks": TRAILING_WEEKS,
            "current_range": [cur13["week_label"].iloc[0], cur13["week_label"].iloc[-1]],
            "ly_range": [ly13["week_label"].iloc[0], ly13["week_label"].iloc[-1]],
            "current": s13,
            "last_year": l13,
            "yoy": {k: r(pct(s13[k], l13[k])) for k in s13},
            "customers": window_customer_split(con, cur13["week_start"].iloc[0], ws),
            "customers_ly": window_customer_split(con, ly13["week_start"].iloc[0], ly_start),
            "bridge": {k: r(v, 2) for k, v in revenue_bridge(period(ly13), period(cur13)).items()},
            "large_order_share": r(s13["large_order_sales"] / s13["gross_sales"]),
            "large_order_share_ly": r(l13["large_order_sales"] / l13["gross_sales"]),
            "weekly_large_order_share_min": r(cur13["large_order_share"].min()),
            "weekly_large_order_share_max": r(cur13["large_order_share"].max()),
        },
        "movers_up": up[["stock_code", "description", "net_sales_cw", "net_sales_ly", "change"]].to_dict("records"),
        "movers_down": down[["stock_code", "description", "net_sales_cw", "net_sales_ly", "change"]].to_dict("records"),
        "data_notes": {
            "complete_weeks": int(w["is_complete"].sum()),
            "first_week": w.loc[w["is_complete"] == 1, "week_label"].iloc[0],
            "last_week": w.loc[w["is_complete"] == 1, "week_label"].iloc[-1],
        },
    }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", help="ISO week label such as 2011-W48 (default: latest complete)")
    args = ap.parse_args()

    con = sqlite3.connect(DB_PATH)
    w = weekly(con)
    cw = pick_week(w, args.week)

    OUTPUTS.mkdir(parents=True, exist_ok=True)
    DASHBOARDS.mkdir(parents=True, exist_ok=True)
    complete = w[w["is_complete"] == 1]
    complete.to_csv(OUTPUTS / "weekly_metrics.csv", index=False)
    complete.to_csv(DASHBOARDS / "tableau_weekly_metrics.csv", index=False)
    cweek = pd.read_sql((SQL_DIR / "country_week.sql").read_text(), con)
    cweek.to_csv(OUTPUTS / "country_week.csv", index=False)
    cweek.to_csv(DASHBOARDS / "tableau_country_week.csv", index=False)
    top_movers(con, cw["week_start"]).head(50).to_csv(
        OUTPUTS / f"top_movers_{cw['week_label']}.csv", index=False)
    pd.read_sql((SQL_DIR / "customer_cohorts.sql").read_text(), con).to_csv(
        OUTPUTS / "customer_cohorts.csv", index=False)

    REPORTS.mkdir(parents=True, exist_ok=True)
    h = headline(con, w, cw)
    (REPORTS / "headline_metrics.json").write_text(json.dumps(h, indent=2, default=str))
    print(f"Report week {h['report_week']['label']}: net sales {h['current']['net_sales']:,.0f} "
          f"({h['wow']['net_sales']:+.1%} WoW, {h['yoy']['net_sales']:+.1%} YoY)")


if __name__ == "__main__":
    main()
