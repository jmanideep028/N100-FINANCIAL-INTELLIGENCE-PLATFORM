"""Sixteen data-quality rules, DQ-01 to DQ-16 (Sprint 1, Day 3)."""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from src.etl.normaliser import normalize_ticker

FAIL_COLS = [
    "rule_id",
    "severity",
    "table",
    "company_id",
    "year",
    "field",
    "issue",
    "action",
]
YEAR_RE = re.compile(r"^\d{4}-\d{2}$")
TS_KEY = ["company_id", "year"]


def _frame(rule: str, severity: str, table: str, action: str, recs: list[dict]):
    """Build a failures DataFrame from violation records."""
    rows = [
        {
            "rule_id": rule,
            "severity": severity,
            "table": table,
            "company_id": r.get("company_id", ""),
            "year": r.get("year", ""),
            "field": r.get("field", ""),
            "issue": r["issue"],
            "action": action,
        }
        for r in recs
    ]
    return pd.DataFrame(rows, columns=FAIL_COLS)


def _from_mask(df, mask, rule, severity, table, action, field, issue):
    """Violation records for every row where mask is True."""
    recs = []
    for _, row in df[mask].iterrows():
        year = row["year"] if "year" in df.columns else row.get("Year", "")
        recs.append(
            {
                "company_id": row.get("company_id", ""),
                "year": year,
                "field": field,
                "issue": issue(row) if callable(issue) else issue,
            }
        )
    return _frame(rule, severity, table, action, recs)


def dq01_company_pk(companies: pd.DataFrame) -> pd.DataFrame:
    """DQ-01 (CRITICAL): companies.id must be unique."""
    dup = companies["id"].duplicated(keep=False)
    return _from_mask(
        companies.rename(columns={"id": "company_id"}),
        dup,
        "DQ-01",
        "CRITICAL",
        "companies",
        "Halt load; investigate duplicate ticker",
        "id",
        "duplicate company id",
    )


def dq02_annual_pk(df: pd.DataFrame, table: str, key: Sequence[str] = TS_KEY):
    """DQ-02 (CRITICAL): no duplicate (company_id, year); keep last occurrence."""
    key = list(key)
    skip = {"id", *key}
    num = [c for c in df.columns if c not in skip]
    every = df[df.duplicated(key, keep=False)]
    conflict = {k for k, g in every.groupby(key) if len(g[num].drop_duplicates()) > 1}
    extra = df.duplicated(key, keep="last")
    sub = df[extra].copy()
    sub["_k"] = list(zip(*[sub[c] for c in key], strict=True)) if len(sub) else []
    year_col = key[1]
    recs = []
    for _, r in sub.iterrows():
        kind = "conflicting values" if r["_k"] in conflict else "identical values"
        recs.append(
            {
                "company_id": r[key[0]],
                "year": r[year_col],
                "field": ",".join(key),
                "issue": f"duplicate key with {kind}",
            }
        )
    return _frame("DQ-02", "CRITICAL", table, "Keep last occurrence; log", recs)


def dq03_fk_integrity(df: pd.DataFrame, table: str, valid_ids: Collection[str]):
    """DQ-03 (CRITICAL): every company_id must exist in companies.id."""
    return _from_mask(
        df,
        ~df["company_id"].isin(set(valid_ids)),
        "DQ-03",
        "CRITICAL",
        table,
        "Reject orphan row",
        "company_id",
        "company_id not in companies",
    )


def dq04_bs_balance(bs: pd.DataFrame) -> pd.DataFrame:
    """DQ-04 (WARNING): |assets - liabilities| / assets must be < 1%."""
    ta = bs["total_assets"]
    mask = (ta > 0) & ((ta - bs["total_liabilities"]).abs() / ta >= 0.01)
    return _from_mask(
        bs,
        mask,
        "DQ-04",
        "WARNING",
        "balancesheet",
        "Flag only; analyst review",
        "total_assets",
        lambda r: f"assets {r.total_assets} vs liabilities {r.total_liabilities}",
    )


def dq05_opm_crosscheck(pl: pd.DataFrame) -> pd.DataFrame:
    """DQ-05 (WARNING): source OPM must match operating_profit/sales within 1 pt."""
    sales = pl["sales"]
    calc = pl["operating_profit"] / sales * 100
    mask = (sales > 0) & ((pl["opm_percentage"] - calc).abs() >= 1.0)
    return _from_mask(
        pl,
        mask,
        "DQ-05",
        "WARNING",
        "profitandloss",
        "Flag; Ratio Engine uses computed OPM",
        "opm_percentage",
        lambda r: f"source OPM {r.opm_percentage} differs from computed",
    )


def dq06_positive_sales(pl: pd.DataFrame, exclude_ids: Collection[str] = ()):
    """DQ-06 (WARNING): sales > 0 for non-bank companies."""
    mask = (pl["sales"] <= 0) & ~pl["company_id"].isin(set(exclude_ids))
    return _from_mask(
        pl,
        mask,
        "DQ-06",
        "WARNING",
        "profitandloss",
        "Flag; exclude from CAGR",
        "sales",
        lambda r: f"sales = {r.sales}",
    )


def dq07_year_format(df: pd.DataFrame, table: str) -> pd.DataFrame:
    """DQ-07 (CRITICAL): year must match YYYY-MM after normalisation."""
    ok = df["year"].astype(str).str.match(YEAR_RE)
    return _from_mask(
        df,
        ~ok,
        "DQ-07",
        "CRITICAL",
        table,
        "Reject row; log raw value",
        "year",
        lambda r: f"unparseable year '{r.year}'",
    )


def dq08_ticker_format(df: pd.DataFrame, table: str, col: str = "company_id"):
    """DQ-08 (CRITICAL): ticker must be 2-12 valid chars after strip/upper."""
    bad = df[col].map(normalize_ticker).isna()
    sub = df.rename(columns={col: "company_id"})
    return _from_mask(
        sub,
        bad,
        "DQ-08",
        "CRITICAL",
        table,
        "Reject row",
        "company_id",
        lambda r: f"invalid ticker '{r.company_id}'",
    )


def dq09_net_cash(cf: pd.DataFrame) -> pd.DataFrame:
    """DQ-09 (WARNING): net_cash_flow must equal CFO+CFI+CFF within 10 Cr."""
    total = cf["operating_activity"] + cf["investing_activity"]
    total = total + cf["financing_activity"]
    mask = (cf["net_cash_flow"] - total).abs() > 10
    return _from_mask(
        cf,
        mask,
        "DQ-09",
        "WARNING",
        "cashflow",
        "Recompute net_cash_flow from components",
        "net_cash_flow",
        lambda r: f"net_cash_flow {r.net_cash_flow} != CFO+CFI+CFF",
    )


def dq10_fixed_assets(bs: pd.DataFrame) -> pd.DataFrame:
    """DQ-10 (WARNING): fixed_assets must be >= 0; negatives coerced to 0."""
    return _from_mask(
        bs,
        bs["fixed_assets"] < 0,
        "DQ-10",
        "WARNING",
        "balancesheet",
        "Coerce to 0",
        "fixed_assets",
        lambda r: f"fixed_assets = {r.fixed_assets}",
    )


def dq11_tax_range(pl: pd.DataFrame) -> pd.DataFrame:
    """DQ-11 (WARNING): 0 <= tax_percentage <= 60."""
    t = pl["tax_percentage"]
    return _from_mask(
        pl,
        (t < 0) | (t > 60),
        "DQ-11",
        "WARNING",
        "profitandloss",
        "Flag; may be one-off deferred tax",
        "tax_percentage",
        lambda r: f"tax_percentage = {r.tax_percentage}",
    )


def dq12_dividend_cap(pl: pd.DataFrame) -> pd.DataFrame:
    """DQ-12 (WARNING): dividend_payout <= 200."""
    return _from_mask(
        pl,
        pl["dividend_payout"] > 200,
        "DQ-12",
        "WARNING",
        "profitandloss",
        "Flag; analyst confirm",
        "dividend_payout",
        lambda r: f"dividend_payout = {r.dividend_payout}",
    )


BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "application/pdf,text/html,*/*",
}


def probe_url(url: str, timeout: int = 10) -> str:
    """Return the final HTTP status (or the error name) for one URL."""
    import requests

    try:
        resp = requests.head(
            url, timeout=timeout, allow_redirects=True, headers=BROWSER_HEADERS
        )
        if resp.status_code >= 400:  # many servers reject HEAD; retry with GET
            with requests.get(
                url, timeout=timeout, headers=BROWSER_HEADERS, stream=True
            ) as got:
                return str(got.status_code)
        return str(resp.status_code)
    except requests.RequestException as exc:
        return type(exc).__name__


def check_urls(urls: Sequence[str], timeout: int = 10, workers: int = 16) -> dict:
    """Map url -> True when the final HTTP status is 200 (needs network)."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        codes = pool.map(lambda u: probe_url(u, timeout), urls)
        return {u: code == "200" for u, code in zip(urls, codes, strict=True)}


def dq13_url_validity(docs: pd.DataFrame, http_ok: dict | None = None):
    """DQ-13 (WARNING): Annual_Report must be a URL (and HTTP 200 if checked)."""
    url = docs["Annual_Report"]
    missing = url.isna() | ~url.astype(str).str.startswith("http")
    out = _from_mask(
        docs,
        missing,
        "DQ-13",
        "WARNING",
        "documents",
        "Log; keep row",
        "Annual_Report",
        "missing or malformed URL",
    )
    if http_ok:
        alive = url.map(lambda u: http_ok.get(u, True))
        dead = ~missing & ~alive
        out = pd.concat(
            [
                out,
                _from_mask(
                    docs,
                    dead,
                    "DQ-13",
                    "WARNING",
                    "documents",
                    "Log; keep row",
                    "Annual_Report",
                    "URL did not return HTTP 200",
                ),
            ],
            ignore_index=True,
        )
    return out


def dq14_eps_sign(pl: pd.DataFrame) -> pd.DataFrame:
    """DQ-14 (WARNING): eps > 0 whenever net_profit > 0."""
    return _from_mask(
        pl,
        (pl["net_profit"] > 0) & (pl["eps"] <= 0),
        "DQ-14",
        "WARNING",
        "profitandloss",
        "Flag; use net_profit/shares",
        "eps",
        lambda r: f"eps {r.eps} with net_profit {r.net_profit}",
    )


def dq15_strict_balance(bs: pd.DataFrame) -> pd.DataFrame:
    """DQ-15 (INFO): total_liabilities == total_assets exactly (counter only)."""
    return _from_mask(
        bs,
        bs["total_assets"] != bs["total_liabilities"],
        "DQ-15",
        "INFO",
        "balancesheet",
        "Counted in load_audit only",
        "total_assets",
        "assets and liabilities differ",
    )


def dq16_coverage(tables: dict, valid_ids: Collection[str], min_years: int = 5):
    """DQ-16 (WARNING): each company needs >= 5 years in P&L, BS and CF."""
    recs = []
    for name in ("profitandloss", "balancesheet", "cashflow"):
        counts = tables[name].groupby("company_id")["year"].nunique()
        for cid in sorted(set(valid_ids)):
            n = int(counts.get(cid, 0))
            if n < min_years:
                recs.append(
                    {
                        "company_id": cid,
                        "field": name,
                        "issue": f"only {n} year(s) of data (need {min_years})",
                    }
                )
    return _frame("DQ-16", "WARNING", "coverage", "Exclude from CAGR if < 3 yrs", recs)


def from_rejects(rejects: pd.DataFrame) -> pd.DataFrame:
    """Turn loader rejections (bad year / ticker) into DQ-07 / DQ-08 rows."""
    recs = []
    for _, r in rejects.iterrows():
        is_year = r["reason"] == "PARSE_ERROR"
        recs.append(
            {
                "rule_id": "DQ-07" if is_year else "DQ-08",
                "severity": "CRITICAL",
                "table": r["table"],
                "company_id": r["company_id"],
                "year": r["raw_value"] if is_year else "",
                "field": r["column"],
                "issue": f"unparseable {r['column']} '{r['raw_value']}'",
                "action": "Reject row; log raw value",
            }
        )
    return pd.DataFrame(recs, columns=FAIL_COLS)


def fix_net_cash(cf: pd.DataFrame) -> pd.DataFrame:
    """Apply DQ-09 action: recompute net_cash_flow where it is off by > 10."""
    out = cf.copy()
    total = out["operating_activity"] + out["investing_activity"]
    total = total + out["financing_activity"]
    bad = (out["net_cash_flow"] - total).abs() > 10
    out.loc[bad, "net_cash_flow"] = total[bad]
    return out


def fix_fixed_assets(bs: pd.DataFrame) -> pd.DataFrame:
    """Apply DQ-10 action: coerce negative fixed_assets to 0."""
    out = bs.copy()
    out.loc[out["fixed_assets"] < 0, "fixed_assets"] = 0
    return out
