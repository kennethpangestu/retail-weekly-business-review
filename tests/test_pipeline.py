import sqlite3

import pandas as pd
import pytest
from openpyxl import load_workbook

from wbr import ROOT
from wbr.definitions import METRICS, markdown_table
from wbr.excel_report import build
from wbr.load import build_database
from wbr.memo import render
from wbr.metrics import headline, pick_week, weekly
from wbr.quality import run_checks


def test_quality_checks_pass_on_sample(sample_db):
    con, log = sample_db
    failed = [(n, d) for n, ok, d in run_checks(con, log) if not ok]
    assert failed == []


def test_weekly_view_has_contiguous_mondays(sample_db):
    con, _ = sample_db
    w = weekly(con)
    starts = pd.to_datetime(w["week_start"])
    assert (starts.dt.dayofweek == 0).all()
    assert (starts.diff().dropna() == pd.Timedelta(days=7)).all()


def test_yoy_matches_manual_calculation(sample_db):
    con, _ = sample_db
    w = weekly(con).set_index("week_start")
    row = w.loc["2011-11-28"]
    ly = w.loc["2010-11-29"]
    assert row["net_sales_yoy"] == pytest.approx(row["net_sales"] / ly["net_sales"] - 1)
    assert row["net_sales_ly"] == pytest.approx(ly["net_sales"])


def _mini_raw():
    """One customer: orders in week A, again 2 weeks later (retained), then after 45 weeks (reactivated)."""
    base = pd.Timestamp("2010-01-04 10:00")
    dates = [base, base + pd.Timedelta(weeks=2), base + pd.Timedelta(weeks=47)]
    recs = [(f"{600000 + i}", "85123A", "X", 2, d, 5.0, 12345.0, "United Kingdom") for i, d in enumerate(dates)]
    recs.append(("600010", "85123A", "X", 1, base, 5.0, None, "United Kingdom"))  # a guest order
    df = pd.DataFrame(recs, columns=["Invoice", "StockCode", "Description", "Quantity",
                                     "InvoiceDate", "Price", "CustomerID", "Country"])
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df


def test_new_reactivated_and_retained_logic(tmp_path):
    con, _ = build_database(_mini_raw(), db_path=tmp_path / "mini.db")
    w = weekly(con).set_index("week_start")
    assert w.loc["2010-01-04", "new_reactivated_customers"] == 1   # first order
    assert w.loc["2010-01-04", "first_time_customers"] == 1
    assert w.loc["2010-01-04", "guest_sales"] == pytest.approx(5.0)
    assert w.loc["2010-01-18", "retained_customers"] == 1          # ordered 2 weeks earlier
    assert w.loc["2010-11-29", "new_reactivated_customers"] == 1   # 45 weeks since last order
    assert w.loc["2010-11-29", "first_time_customers"] == 0
    con.close()


def test_headline_memo_and_excel_build(sample_db, tmp_path):
    con, _ = sample_db
    w = weekly(con)
    cw = pick_week(w, "2011-W48")
    h = headline(con, w, cw)
    b = h["bridge_yoy_week"]
    assert b["total_change"] == pytest.approx(h["current"]["net_sales"] - h["last_year"]["net_sales"], abs=0.05)

    memo = render(h)
    assert "2011-W48" in memo and "## Watch items and asks" in memo

    out = tmp_path / "WBR_report.xlsx"
    complete = w[w["is_complete"] == 1]
    country = pd.DataFrame({"week_start": ["2011-11-28"], "iso_year": [2011], "country": ["United Kingdom"],
                            "is_domestic": [1], "net_sales": [1.0], "orders": [1], "active_customers": [1]})
    build(complete, country, out)
    wb = load_workbook(out)
    rep = wb["WBR"]
    assert rep["C4"].value == complete["week_label"].iloc[-1]
    fields = [rep.cell(8 + i, 10).value for i in range(len(METRICS))]
    assert fields == [m["field"] for m in METRICS]
    assert str(rep["C8"].value).startswith("=IFERROR(INDEX(")
    assert {"Data", "CountryWeek", "Settings", "Definitions", "Alerts"} <= set(wb.sheetnames)


def test_metric_docs_are_up_to_date():
    doc = (ROOT / "docs" / "metric_definitions.md").read_text()
    assert markdown_table() in doc
