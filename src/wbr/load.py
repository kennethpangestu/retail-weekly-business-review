"""Build the SQLite star schema from the raw CSV.

Usage:
    python -m wbr.load
"""

from __future__ import annotations

import json
import sqlite3

import pandas as pd

from wbr import DB_PATH, OUTPUTS, RAW_CSV, SQL_DIR
from wbr.clean import clean, read_raw

DOMESTIC = "United Kingdom"
LOOKBACK_DAYS = 273  # must match the 273 in sql/weekly_metrics.sql


def build_dim_week(lines: pd.DataFrame, first_ts: pd.Timestamp, last_ts: pd.Timestamp) -> pd.DataFrame:
    weeks = pd.date_range(lines["week_start"].min(), lines["week_start"].max(), freq="7D")
    sale_days = (lines[lines["line_type"] == "sale"]
                 .groupby("week_start")["invoice_date"].nunique())
    dim = pd.DataFrame({"week_start": weeks})
    dim["week_end"] = dim["week_start"] + pd.Timedelta(days=6)
    iso = dim["week_start"].dt.isocalendar()
    dim["iso_year"] = iso["year"].astype(int)
    dim["iso_week"] = iso["week"].astype(int)
    dim["week_label"] = dim["iso_year"].astype(str) + "-W" + dim["iso_week"].astype(str).str.zfill(2)
    dim["trading_days"] = dim["week_start"].map(sale_days).fillna(0).astype(int)
    # Complete = the data covers Monday through Sunday of that week.
    dim["is_complete"] = ((dim["week_start"] >= first_ts.normalize())
                          & (dim["week_end"] <= last_ts.normalize())).astype(int)
    # The shop trades Mon-Fri and Sun (no Saturdays), so a normal week has 6 trading days.
    # Bank holidays and the Christmas shutdown make "short" weeks.
    dim["is_short_week"] = (dim["trading_days"] < 5).astype(int)
    # The new/reactivated customer metric looks back 39 weeks (273 days).
    dim["lookback_complete"] = (dim["week_start"] - pd.Timedelta(days=LOOKBACK_DAYS)
                                >= first_ts.normalize()).astype(int)
    return dim


def build_dims(lines: pd.DataFrame) -> dict[str, pd.DataFrame]:
    sales = lines[lines["line_type"] == "sale"]

    ident = sales.dropna(subset=["customer_id"])
    first = ident.groupby("customer_id").agg(first_order_date=("invoice_date", "min"),
                                             first_order_week=("week_start", "min"))
    home = (ident.groupby(["customer_id", "country"]).size().reset_index(name="n")
            .sort_values(["customer_id", "n", "country"], ascending=[True, False, True])
            .drop_duplicates("customer_id").set_index("customer_id")["country"])
    dim_customer = first.join(home.rename("home_country")).reset_index()

    # Description: the most frequent one per stock code (codes are sometimes relabelled).
    desc = (lines.groupby(["stock_code", "description"]).size().reset_index(name="n")
            .sort_values(["stock_code", "n"], ascending=[True, False])
            .drop_duplicates("stock_code").set_index("stock_code")["description"])
    first_sold = sales.groupby("stock_code")["week_start"].min()
    dim_product = pd.DataFrame({"stock_code": sorted(lines["stock_code"].unique())})
    dim_product["description"] = dim_product["stock_code"].map(desc)
    dim_product["first_sold_week"] = dim_product["stock_code"].map(first_sold)

    dim_country = pd.DataFrame({"country": sorted(lines["country"].unique())})
    dim_country["is_domestic"] = (dim_country["country"] == DOMESTIC).astype(int)
    return {"dim_customer": dim_customer, "dim_product": dim_product, "dim_country": dim_country}


def _dates_to_text(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            fmt = "%Y-%m-%d %H:%M:%S" if col.endswith("_ts") else "%Y-%m-%d"
            out[col] = out[col].dt.strftime(fmt)
    return out


def build_database(raw: pd.DataFrame, db_path=DB_PATH) -> tuple[sqlite3.Connection, list[dict]]:
    lines, log = clean(raw)
    dims = build_dims(lines)
    dims["dim_week"] = build_dim_week(lines, raw["InvoiceDate"].min(), raw["InvoiceDate"].max())

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript((SQL_DIR / "schema.sql").read_text())
    for name in ["dim_week", "dim_customer", "dim_product", "dim_country"]:
        _dates_to_text(dims[name]).to_sql(name, con, if_exists="append", index=False)
    fact = lines.drop(columns=["description"])
    _dates_to_text(fact).to_sql("fact_sales_line", con, if_exists="append", index=False,
                                chunksize=100_000)
    con.executescript((SQL_DIR / "weekly_metrics.sql").read_text())
    con.commit()
    return con, log


def main() -> None:
    raw = read_raw(RAW_CSV)
    con, log = build_database(raw)
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    (OUTPUTS / "cleaning_log.json").write_text(json.dumps(log, indent=2))
    n = con.execute("SELECT COUNT(*) FROM fact_sales_line").fetchone()[0]
    print(f"Loaded {n:,} fact rows into {DB_PATH}")
    for row in log:
        print(f"  {row['step']:<48} {row['rows']:>10,}")
    con.close()


if __name__ == "__main__":
    main()
