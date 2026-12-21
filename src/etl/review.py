"""Day-6 manual data-quality review: compare the database with the Excel source."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.etl.loader import DB_PATH, ROOT, load_all

REVIEW_TICKERS = ("TCS", "HDFCBANK", "RELIANCE", "SUNPHARMA", "TATASTEEL")
STATEMENTS = ("profitandloss", "balancesheet", "cashflow")
# net_cash_flow is excluded: DQ-09 may legitimately recompute it
SKIP_COLS = {"id", "company_id", "year", "net_cash_flow"}


def compare_company(conn, source: dict, ticker: str) -> list[dict]:
    """Compare one company's DB rows with the normalised source rows."""
    out = []
    for name in STATEMENTS:
        src = source[name]
        src = src[src["company_id"] == ticker].drop_duplicates(
            ["company_id", "year"], keep="last"
        )
        db = pd.read_sql(
            f"SELECT * FROM {name} WHERE company_id = ?", conn, params=(ticker,)
        )
        cols = [c for c in db.columns if c not in SKIP_COLS]
        merged = src.merge(db, on=["company_id", "year"], suffixes=("_s", "_d"))
        mismatches = 0
        for col in cols:
            a, b = merged[f"{col}_s"].astype(float), merged[f"{col}_d"].astype(float)
            mismatches += int((~((a - b).abs() < 1e-9) & ~(a.isna() & b.isna())).sum())
        years = sorted(db["year"])
        out.append(
            {
                "ticker": ticker,
                "table": name,
                "source_rows": len(src),
                "db_rows": len(db),
                "matched": len(merged),
                "value_mismatches": mismatches,
                "first_year": years[0] if years else "",
                "last_year": years[-1] if years else "",
                "under_5_years": len(db) < 5,
            }
        )
    return out


def coverage_summary(conn) -> dict:
    """Coverage stats behind gate AC-02 (>= 10 years in P&L, BS and CF)."""
    total = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    ok = conn.execute(
        """SELECT COUNT(*) FROM companies c WHERE
           (SELECT COUNT(*) FROM profitandloss WHERE company_id = c.id) >= 10 AND
           (SELECT COUNT(*) FROM balancesheet  WHERE company_id = c.id) >= 10 AND
           (SELECT COUNT(*) FROM cashflow      WHERE company_id = c.id) >= 10"""
    ).fetchone()[0]
    short = conn.execute(
        """SELECT c.id, (SELECT COUNT(*) FROM profitandloss WHERE company_id = c.id),
                  (SELECT COUNT(*) FROM balancesheet WHERE company_id = c.id),
                  (SELECT COUNT(*) FROM cashflow WHERE company_id = c.id)
           FROM companies c ORDER BY 1"""
    ).fetchall()
    return {"total": total, "with_10_years": ok, "per_company": short}


def run_review(db_path: Path = DB_PATH, out_dir: Path | None = None) -> pd.DataFrame:
    """Run the review and write output/day6_review.md; return the results table."""
    out_dir = Path(out_dir) if out_dir else ROOT / "output"
    source = load_all(log=False)
    with sqlite3.connect(db_path) as conn:
        rows = []
        for ticker in REVIEW_TICKERS:
            rows += compare_company(conn, source, ticker)
        cov = coverage_summary(conn)
    res = pd.DataFrame(rows)
    short = [(c, a, b, d) for c, a, b, d in cov["per_company"] if min(a, b, d) < 5]
    lines = [
        "# Day 6: Manual Data Quality Review",
        "",
        f"Companies reviewed: {', '.join(REVIEW_TICKERS)}",
        "",
        res.to_markdown(index=False)
        if hasattr(res, "to_markdown")
        else res.to_string(),
        "",
        "## Coverage (gate AC-02)",
        f"- Companies with >= 10 years in P&L, BS and CF: "
        f"{cov['with_10_years']} / {cov['total']} "
        f"({cov['with_10_years'] / cov['total']:.0%})",
        f"- Companies with < 5 years in any statement: {len(short)}",
    ]
    lines += [f"  - {c}: P&L {a}, BS {b}, CF {d}" for c, a, b, d in short]
    verdict = "PASS" if res["value_mismatches"].sum() == 0 else "FAIL"
    lines += [
        "",
        f"Value mismatches across all 5 companies: "
        f"{int(res['value_mismatches'].sum())} -> **{verdict}**",
    ]
    (out_dir / "day6_review.md").write_text("\n".join(lines), encoding="utf-8")
    return res


if __name__ == "__main__":
    print(run_review().drop(columns=["under_5_years"]).to_string(index=False))
    print(
        (ROOT / "output" / "day6_review.md").read_text(encoding="utf-8").split("##")[-1]
    )
