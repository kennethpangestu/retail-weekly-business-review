import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wbr.clean import read_raw  # noqa: E402
from wbr.load import build_database  # noqa: E402

SAMPLE = ROOT / "tests" / "fixtures" / "online_retail_sample.csv.gz"


@pytest.fixture(scope="session")
def sample_raw():
    """About 2% of the real invoices, plus some exact duplicate rows."""
    return read_raw(SAMPLE)


@pytest.fixture(scope="session")
def sample_db(sample_raw, tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "wbr.db"
    con, log = build_database(sample_raw, db_path=db)
    yield con, log
    con.close()
