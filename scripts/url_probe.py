"""Diagnose annual-report links: print the real HTTP status of a few URLs."""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.etl.loader import DB_PATH  # noqa: E402
from src.etl.validator import probe_url  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
with sqlite3.connect(DB_PATH) as conn:
    rows = conn.execute(
        "SELECT company_id, Year, Annual_Report FROM documents "
        "WHERE Annual_Report LIKE 'http%' ORDER BY RANDOM() LIMIT ?",
        (N,),
    ).fetchall()
for company, year, url in rows:
    print(f"{probe_url(url):<22} {company} {year} {url}")
