"""Cleaning rules: turn raw invoice lines into classified, analysis-ready lines.

Every rule is counted in a cleaning log so the numbers in the report can be
reconciled back to the raw file (see docs/decisions.md for the reasoning).
"""

from __future__ import annotations

import pandas as pd

# A merchandise StockCode is five digits plus an optional letter suffix
# (e.g. 85123A), or one of the "DCGS" products sold through dotcomgiftshop.
MERCH_PATTERN = r"^(\d{5}[A-Za-z]{0,2}|DCGS\d{4}[A-Za-z]?)$"

LINE_TYPES = ("sale", "cancellation", "non_merch", "adjustment",
              "zero_price", "stock_adjustment")


def read_raw(path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"Invoice": str, "StockCode": str,
                                  "Description": str, "Country": str})
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df


def classify(df: pd.DataFrame) -> pd.Series:
    """Return a line_type for every row. Order matters: first match wins."""
    invoice = df["Invoice"].str.upper()
    is_merch = df["StockCode"].str.match(MERCH_PATTERN, na=False)
    out = pd.Series("sale", index=df.index, dtype=object)
    out[df["Price"] <= 0] = "zero_price"
    out[df["Quantity"] < 0] = "stock_adjustment"           # negative qty, not a cancel
    out[~is_merch] = "non_merch"                           # postage, fees, vouchers, tests
    out[invoice.str.startswith("C") & is_merch] = "cancellation"
    out[invoice.str.startswith("A")] = "adjustment"        # bad-debt write-offs
    return out


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    log = [{"step": "raw rows", "rows": len(raw)}]

    df = raw.drop_duplicates().copy()
    log.append({"step": "dropped exact duplicate rows", "rows": len(raw) - len(df)})

    df["line_type"] = classify(df)
    for t in LINE_TYPES:
        log.append({"step": f"line_type = {t}", "rows": int((df["line_type"] == t).sum())})

    df["CustomerID"] = df["CustomerID"].astype("Int64")
    df["line_value"] = (df["Quantity"] * df["Price"]).round(2)
    df["invoice_date"] = df["InvoiceDate"].dt.normalize()
    # ISO week starting Monday.
    df["week_start"] = df["invoice_date"] - pd.to_timedelta(df["invoice_date"].dt.dayofweek, unit="D")

    keep = df[df["line_type"].isin(["sale", "cancellation"])].copy()
    log.append({"step": "rows kept for metrics (sales + cancellations)", "rows": len(keep)})
    keep = keep.rename(columns={"Invoice": "invoice", "StockCode": "stock_code",
                                "Description": "description", "Quantity": "quantity",
                                "Price": "unit_price", "CustomerID": "customer_id",
                                "Country": "country", "InvoiceDate": "invoice_ts"})
    cols = ["invoice", "invoice_ts", "invoice_date", "week_start", "stock_code",
            "description", "quantity", "unit_price", "line_value", "customer_id",
            "country", "line_type"]
    return keep[cols].reset_index(drop=True), log
