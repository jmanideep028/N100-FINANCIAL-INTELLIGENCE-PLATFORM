"""Excel loader and SQLite builder for the 12 source files (Sprint 1)."""

from __future__ import annotations

import argparse
import logging
import sqlite3
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.etl import validator as dq
from src.etl.normaliser import PARSE_ERROR, normalize_ticker, normalize_year

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "nifty100.db"
SCHEMA_PATH = ROOT / "db" / "schema.sql"
CORE = (
    "companies",
    "profitandloss",
    "balancesheet",
    "cashflow",
    "analysis",
    "documents",
    "prosandcons",
)
SUPPORTING = (
    "sectors",
    "stock_prices",
    "market_cap",
    "financial_ratios",
    "peer_groups",
)
# FK-safe insertion order (parents first)
LOAD_ORDER = (
    "companies",
    "sectors",
    "profitandloss",
    "balancesheet",
    "cashflow",
    "analysis",
    "documents",
    "prosandcons",
    "stock_prices",
    "market_cap",
    "financial_ratios",
    "peer_groups",
)
# Fiscal-year labels that must become YYYY-MM. market_cap.year and
# documents.Year are plain calendar years and are left untouched.
YEAR_TABLES = ("profitandloss", "balancesheet", "cashflow", "financial_ratios")
DEDUPE_KEYS = {
    "profitandloss": ["company_id", "year"],
    "balancesheet": ["company_id", "year"],
    "cashflow": ["company_id", "year"],
    "financial_ratios": ["company_id", "year"],
    "documents": ["company_id", "Year"],
}
# Known typos in the source files, confirmed against the data:
# AGTL cash-flow rows (2018-2024) match ATGL (Adani Total Gas) P&L years exactly.
TICKER_ALIASES = {"AGTL": "ATGL"}
REJECT_COLS = ["table", "excel_row", "company_id", "column", "raw_value", "reason"]


def source_path(name: str) -> Path:
    """Return the Excel path for a dataset name."""
    folder = "raw" if name in CORE else "supporting"
    return ROOT / "data" / folder / f"{name}.xlsx"


def read_excel(name: str) -> pd.DataFrame:
    """Read a source file: header=1 for core files, header=0 for supplementary."""
    if name not in CORE and name not in SUPPORTING:
        raise ValueError(f"Unknown dataset: {name}")
    header = 1 if name in CORE else 0
    return pd.read_excel(source_path(name), header=header)


def load_table(name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load one dataset; return (clean rows, rejected rows with reasons)."""
    df = read_excel(name)
    key = "id" if name == "companies" else "company_id"
    raw_keys = df[key].copy()
    df[key] = raw_keys.map(normalize_ticker)
    corrected = df.loc[df[key].isin(TICKER_ALIASES), key].value_counts().to_dict()
    df[key] = df[key].replace(TICKER_ALIASES)
    offset = 3 if name in CORE else 2  # Excel row = index + header rows + 1
    rejects: list[dict] = []

    bad = df[key].isna()
    for idx in df.index[bad]:
        rejects.append(
            {
                "table": name,
                "excel_row": idx + offset,
                "company_id": raw_keys[idx],
                "column": key,
                "raw_value": raw_keys[idx],
                "reason": "INVALID_TICKER",
            }
        )

    if name in YEAR_TABLES:
        raw_years = df["year"].copy()
        df["year"] = raw_years.map(normalize_year)
        bad_year = df["year"] == PARSE_ERROR
        for idx in df.index[bad_year & ~bad]:
            rejects.append(
                {
                    "table": name,
                    "excel_row": idx + offset,
                    "company_id": df[key][idx],
                    "column": "year",
                    "raw_value": raw_years[idx],
                    "reason": PARSE_ERROR,
                }
            )
        bad = bad | bad_year

    if name == "companies":
        names = df["company_name"].astype(str)
        df["company_name"] = names.str.replace(r"\s+", " ", regex=True).str.strip()
    clean = df[~bad].reset_index(drop=True)
    clean.attrs["ticker_corrections"] = corrected
    return clean, pd.DataFrame(rejects, columns=REJECT_COLS)


def load_all_with_rejects() -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Load all 12 datasets; return (tables, all rejected rows)."""
    tables, rejects = {}, []
    for name in CORE + SUPPORTING:
        tables[name], rej = load_table(name)
        rejects.append(rej)
        logger.info("%s: %d rows, %d rejected", name, len(tables[name]), len(rej))
    return tables, pd.concat(rejects, ignore_index=True)


def load_all(log: bool = True) -> dict[str, pd.DataFrame]:
    """Load all 12 datasets; write output/parse_failures.csv if log=True."""
    tables, rejects = load_all_with_rejects()
    if log:
        out = ROOT / "output"
        out.mkdir(exist_ok=True)
        rejects.to_csv(out / "parse_failures.csv", index=False)
    return tables


def clean_tables(tables: dict, valid_ids: set[str]):
    """Drop orphan rows then duplicates (keep last); return (clean, counts)."""
    clean, counts = {}, {}
    for name, df in tables.items():
        orphans = dups = 0
        if name != "companies":
            keep = df["company_id"].isin(valid_ids)
            orphans = int((~keep).sum())
            df = df[keep]
        if name in DEDUPE_KEYS:
            before = len(df)
            df = df.drop_duplicates(DEDUPE_KEYS[name], keep="last")
            dups = before - len(df)
        clean[name] = df.reset_index(drop=True)
        counts[name] = {"orphan": orphans, "duplicate": dups}
    return clean, counts


def _critical_unresolved(final: dict, valid_ids: set[str]) -> int:
    """Re-run the CRITICAL rules on the final tables; must return 0."""
    n = len(dq.dq01_company_pk(final["companies"]))
    for name, df in final.items():
        if name == "companies":
            continue
        n += len(dq.dq03_fk_integrity(df, name, valid_ids))
        if name in DEDUPE_KEYS:
            n += len(dq.dq02_annual_pk(df, name, DEDUPE_KEYS[name]))
        if name in YEAR_TABLES:
            n += len(dq.dq07_year_format(df, name))
    return n


def build_database(
    db_path: Path = DB_PATH, out_dir: Path | None = None, check_urls: bool = False
) -> dict:
    """Run the full ETL: load, validate, clean, write SQLite, write audit files."""
    t_start = time.time()
    out_dir = Path(out_dir) if out_dir else ROOT / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    tables, rejects = load_all_with_rejects()
    rows_in = {n: len(tables[n]) + int((rejects["table"] == n).sum()) for n in tables}
    valid = set(tables["companies"]["id"])

    # structural rules on loaded data
    dq01 = dq.dq01_company_pk(tables["companies"])
    if not dq01.empty:  # DQ-01 action: halt the load
        dq01.to_csv(out_dir / "validation_failures.csv", index=False)
        raise RuntimeError(f"DQ-01: {len(dq01)} duplicate company id(s); load halted")
    parts = [dq.from_rejects(rejects), dq01]
    for name, df in tables.items():
        if name != "companies":
            parts.append(dq.dq03_fk_integrity(df, name, valid))
    no_orphans = {
        n: (d if n == "companies" else d[d["company_id"].isin(valid)])
        for n, d in tables.items()
    }
    for name, key in DEDUPE_KEYS.items():
        parts.append(dq.dq02_annual_pk(no_orphans[name], name, key))

    base, counts = clean_tables(tables, valid)

    # row-level rules on clean (deduplicated, orphan-free) data
    banks = set(
        base["sectors"].loc[
            base["sectors"]["broad_sector"] == "Financials", "company_id"
        ]
    )
    pl, bs, cf = base["profitandloss"], base["balancesheet"], base["cashflow"]
    parts += [
        dq.dq04_bs_balance(bs),
        dq.dq05_opm_crosscheck(pl),
        dq.dq06_positive_sales(pl, banks),
        dq.dq09_net_cash(cf),
        dq.dq10_fixed_assets(bs),
        dq.dq11_tax_range(pl),
        dq.dq12_dividend_cap(pl),
        dq.dq14_eps_sign(pl),
        dq.dq16_coverage(base, valid),
    ]
    http_ok = None
    docs = base["documents"]
    if check_urls:
        urls = docs["Annual_Report"].dropna().astype(str)
        http_ok = dq.check_urls(urls[urls.str.startswith("http")].unique().tolist())
    if http_ok is not None and not any(http_ok.values()):
        logger.warning(
            "Every URL failed: likely blocked or offline. is_url_valid left NULL."
        )
        http_ok = None
    parts.append(dq.dq13_url_validity(docs, http_ok))
    dq15_count = len(dq.dq15_strict_balance(bs))

    final = dict(base)
    final["cashflow"] = dq.fix_net_cash(cf)
    final["balancesheet"] = dq.fix_fixed_assets(bs)
    if http_ok is not None:
        final["documents"] = docs.assign(
            is_url_valid=docs["Annual_Report"]
            .map(http_ok)
            .map(lambda v: None if pd.isna(v) else int(bool(v)))
        )
    unresolved = _critical_unresolved(final, valid)

    # write SQLite
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    audit = []
    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.execute("PRAGMA foreign_keys = ON")
        for name in LOAD_ORDER:
            t0 = time.time()
            df = final[name].copy()
            if name == "peer_groups":
                df["is_benchmark"] = df["is_benchmark"].astype(int)
            df.to_sql(name, conn, if_exists="append", index=False)
            rows_out = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            n_parse = int((rejects["table"] == name).sum())
            c = counts[name]
            audit.append(
                {
                    "table": name,
                    "rows_in": rows_in[name],
                    "rows_out": rows_out,
                    "rejected": rows_in[name] - rows_out,
                    "rejected_parse": n_parse,
                    "rejected_orphan": c["orphan"],
                    "rejected_duplicate": c["duplicate"],
                    "critical_unresolved": 0,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "runtime_s": round(time.time() - t0, 3),
                    "notes": f"DQ-15 strict-balance mismatches: {dq15_count}"
                    if name == "balancesheet"
                    else "SIMULATED dataset"
                    if name in ("stock_prices", "market_cap")
                    else "",
                }
            )
        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    audit_df = pd.DataFrame(audit)
    audit_df.loc[audit_df["table"] == "companies", "critical_unresolved"] = unresolved
    audit_df.to_csv(out_dir / "load_audit.csv", index=False)
    fixes = [
        {
            "table": n,
            "from_ticker": a,
            "to_ticker": TICKER_ALIASES[a],
            "rows": k,
            "reason": "source typo, verified against P&L years",
        }
        for n, df in tables.items()
        for a, k in df.attrs.get("ticker_corrections", {}).items()
    ]
    pd.DataFrame(
        fixes, columns=["table", "from_ticker", "to_ticker", "rows", "reason"]
    ).to_csv(out_dir / "data_corrections.csv", index=False)
    failures = pd.concat(parts, ignore_index=True)[dq.FAIL_COLS]
    failures.to_csv(out_dir / "validation_failures.csv", index=False)
    rejects.to_csv(out_dir / "parse_failures.csv", index=False)
    return {
        "audit": audit_df,
        "failures": failures,
        "fk_violations": fk_violations,
        "critical_unresolved": unresolved,
        "runtime_s": round(time.time() - t_start, 2),
    }


def main() -> None:
    """CLI entry: python -m src.etl.loader [--check-urls]."""
    parser = argparse.ArgumentParser(description="Build data/nifty100.db")
    parser.add_argument("--check-urls", action="store_true", help="HEAD-check URLs")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    res = build_database(check_urls=args.check_urls)
    cols = [
        "table",
        "rows_in",
        "rows_out",
        "rejected",
        "rejected_orphan",
        "rejected_duplicate",
        "rejected_parse",
    ]
    print(res["audit"][cols].to_string(index=False))
    f = res["failures"]
    print("\nValidation failures by rule/severity:")
    print(f.groupby(["rule_id", "severity"]).size().to_string())
    print(f"\nFK violations: {len(res['fk_violations'])}")
    print(f"CRITICAL unresolved: {res['critical_unresolved']}")
    print(f"Runtime: {res['runtime_s']}s -> {DB_PATH}")


if __name__ == "__main__":
    main()
