import sys
import time
from pathlib import Path

from streamlit.testing.v1 import AppTest

sys.path[:0] = ["src/dashboard", "."]
pages = sorted(Path("src/dashboard/pages").glob("0*.py"))
for page in pages:
    at = AppTest.from_file(str(page.resolve()), default_timeout=180).run()
    print(page.name, "FAIL " + at.exception[0].message if at.exception else "OK")

import pandas as pd
import sqlite3

ids = pd.read_sql("select id from companies", sqlite3.connect("data/nifty100.db"))["id"]
at = AppTest.from_file(str(pages[1].resolve()), default_timeout=60).run()
failed, slowest = [], 0.0
for t in ids:
    start = time.time()
    at.selectbox[0].set_value(t).run()
    slowest = max(slowest, time.time() - start)
    if at.exception:
        failed.append(t)
print("profile tickers tested:", len(ids), "failed:", failed)
print(f"slowest profile run: {slowest:.2f}s")
