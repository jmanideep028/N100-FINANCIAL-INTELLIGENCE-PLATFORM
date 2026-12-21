"""Day-1 environment and data check."""

import importlib
import importlib.util
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
CORE = {
    "companies": 92,
    "profitandloss": 1276,
    "balancesheet": 1312,
    "cashflow": 1187,
    "analysis": 20,
    "documents": 1585,
    "prosandcons": 16,
}
SUPP = {
    "sectors": 92,
    "stock_prices": 5520,
    "market_cap": 552,
    "financial_ratios": 1184,
    "peer_groups": 56,
}
LIBS = [
    "pandas",
    "numpy",
    "openpyxl",
    "xlrd",
    "scipy",
    "sklearn",
    "matplotlib",
    "plotly",
    "streamlit",
    "fastapi",
    "uvicorn",
    "reportlab",
    "nltk",
    "pytest",
    "pytest_cov",
    "pytest_html",
    "ruff",
    "pre_commit",
    "dotenv",
]
fails = 0


def report(ok: bool, msg: str) -> None:
    """Print a PASS/FAIL line and count failures."""
    global fails
    print(("PASS  " if ok else "FAIL  ") + msg)
    fails += 0 if ok else 1


print("== Python ==")
report(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]} (need 3.10+)")
print("== Libraries ==")
for lib in LIBS:
    try:
        importlib.import_module(lib)
        report(True, lib)
    except Exception:
        report(False, f"{lib} not installed")

has_black = importlib.util.find_spec("black") is not None
print(
    "INFO  black "
    + ("present" if has_black else "absent (optional: formatting uses ruff format)")
)
print("== Data files ==")
for folder, spec, hdr in (("data/raw", CORE, 1), ("data/supporting", SUPP, 0)):
    for name, expected in spec.items():
        p = Path(folder) / f"{name}.xlsx"
        if not p.exists():
            report(False, f"{p} missing")
            continue
        try:
            n = len(pd.read_excel(p, header=hdr))
            report(n == expected, f"{p}: {n} rows (expected {expected})")
        except Exception as e:
            report(False, f"{p}: {e}")
print("== Config ==")
report(Path(".env").exists(), ".env exists")
report(Path("Makefile").exists(), "Makefile exists")
print("\nRESULT:", "ALL GOOD" if fails == 0 else f"{fails} issue(s)")
