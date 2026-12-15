import pandas as pd

from wbr.clean import classify, clean


def rows(*records):
    cols = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price",
            "CustomerID", "Country"]
    df = pd.DataFrame(records, columns=cols)
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df


SALE = ("500001", "85123A", "WHITE HANGING HEART", 6, "2011-11-30 10:00", 2.55, 17850.0, "United Kingdom")


def test_classify_each_line_type():
    df = rows(
        SALE,
        ("C500002", "85123A", "WHITE HANGING HEART", -6, "2011-11-30 11:00", 2.55, 17850.0, "United Kingdom"),
        ("500003", "POST", "POSTAGE", 1, "2011-11-30 12:00", 18.0, 12583.0, "France"),
        ("A500004", "B", "Adjust bad debt", 1, "2011-11-30 13:00", -11062.06, None, "United Kingdom"),
        ("500005", "21000", "SOMETHING", 10, "2011-11-30 14:00", 0.0, None, "United Kingdom"),
        ("500006", "21001", "DAMAGED", -10, "2011-11-30 15:00", 0.0, None, "United Kingdom"),
        ("500007", "DCGS0058", "MISO PRETTY GUM", 1, "2011-11-30 16:00", 0.83, None, "United Kingdom"),
        ("500008", "gift_0001_20", "Gift Voucher", 1, "2011-11-30 16:00", 17.0, None, "United Kingdom"),
    )
    assert classify(df).tolist() == ["sale", "cancellation", "non_merch", "adjustment",
                                     "zero_price", "stock_adjustment", "sale", "non_merch"]


def test_exact_duplicates_are_dropped_and_logged():
    lines, log = clean(rows(SALE, SALE, SALE))
    assert len(lines) == 1
    steps = {r["step"]: r["rows"] for r in log}
    assert steps["dropped exact duplicate rows"] == 2


def test_line_value_and_iso_week():
    lines, _ = clean(rows(SALE))
    line = lines.iloc[0]
    assert line["line_value"] == 15.30
    # 30 Nov 2011 is a Wednesday; its ISO week starts on Monday 28 Nov.
    assert line["week_start"] == pd.Timestamp("2011-11-28")


def test_only_sales_and_cancellations_are_kept():
    df = rows(SALE, ("500003", "POST", "POSTAGE", 1, "2011-11-30 12:00", 18.0, 12583.0, "France"))
    lines, _ = clean(df)
    assert set(lines["line_type"]) == {"sale"}
