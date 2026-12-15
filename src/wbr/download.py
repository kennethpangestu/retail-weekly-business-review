"""Download the Online Retail II dataset (Chen, 2012; UCI ML Repository, CC BY 4.0).

The official source is the UCI repository, which ships an .xlsx with one sheet
per year (2009-2010 and 2010-2011). If UCI cannot be reached, the script falls
back to the copy bundled in the `onlineretail2` R package on GitHub, which holds
the same 1,067,371 rows.

Usage:
    python -m wbr.download
"""

from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

from wbr import DATA_RAW, RAW_CSV

UCI_ZIP = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
GITHUB_MIRROR = "https://github.com/allanvc/onlineretail2.git"
EXPECTED_ROWS = 1_067_371
COLUMNS = ["Invoice", "StockCode", "Description", "Quantity",
           "InvoiceDate", "Price", "CustomerID", "Country"]


def from_uci() -> pd.DataFrame:
    with urllib.request.urlopen(UCI_ZIP, timeout=120) as resp:
        payload = resp.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        xlsx_name = next(n for n in zf.namelist() if n.endswith(".xlsx"))
        sheets = pd.read_excel(io.BytesIO(zf.read(xlsx_name)), sheet_name=None,
                               dtype={"Invoice": str, "StockCode": str})
    df = pd.concat(sheets.values(), ignore_index=True)
    return df.rename(columns={"Customer ID": "CustomerID"})[COLUMNS]


def from_github_mirror() -> pd.DataFrame:
    import pyreadr  # only needed for the fallback

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "clone", "--depth", "1", "-q", GITHUB_MIRROR, tmp],
                       check=True)
        rda = Path(tmp) / "data" / "onlineretail2.rda"
        df = next(iter(pyreadr.read_r(str(rda)).values()))
    return df[COLUMNS]


def main() -> None:
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    if RAW_CSV.exists():
        print(f"{RAW_CSV} already exists; delete it to download again.")
        return
    try:
        df = from_uci()
        source = "UCI"
    except Exception as exc:  # network blocked, UCI down, etc.
        print(f"UCI download failed ({exc}); using the GitHub mirror.", file=sys.stderr)
        df = from_github_mirror()
        source = "GitHub mirror"
    if len(df) != EXPECTED_ROWS:
        raise SystemExit(f"Expected {EXPECTED_ROWS:,} rows, got {len(df):,} from {source}.")
    df.to_csv(RAW_CSV, index=False)
    print(f"Saved {len(df):,} rows from {source} to {RAW_CSV}")


if __name__ == "__main__":
    main()
