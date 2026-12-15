"""Weekly business review (WBR) pipeline for the UCI Online Retail II dataset."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "wbr.db"
SQL_DIR = ROOT / "sql"
OUTPUTS = ROOT / "outputs"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
DASHBOARDS = ROOT / "dashboards"

DEFAULT_RAW_CSV = DATA_RAW / "online_retail_II.csv"
# Set WBR_RAW_CSV to run the pipeline on another file (CI uses the test sample).
RAW_CSV = Path(os.environ.get("WBR_RAW_CSV", DEFAULT_RAW_CSV))
