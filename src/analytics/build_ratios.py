"""Run the full ratio engine and populate financial_ratios (Sprint 2, Day 12)."""
from __future__ import annotations

import glob
import sqlite3
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from src.analytics import cagr as C
from src.analytics import cashflow_kpis as K
from src.analytics import quality_score as Q
from src.analytics import ratios as R
from src.etl.normaliser import PARSE_ERROR, normalize_ticker, normalize_year

warnings.filterwarnings("ignore")
SEARCH_DIRS = [Path("data/raw"), Path("data/supporting"), Path("data")]
OUT = Path("output")


def _find(name: str) -> str:
    """Locate a source workbook by name in data/raw or data/supporting."""
    for folder in SEARCH_DIRS:
        hits = sorted(glob.glob(str(folder / f"*{name}.xlsx")))
        if hits:
            return hits[0]
    raise FileNotFoundError(f"{name}.xlsx not found in {[str(d) for d in SEARCH_DIRS]}")


def _read(name: str, header: int) -> pd.DataFrame:
    """Read one source workbook by suffix."""
    return pd.read_excel(_find(name), header=header)

def load_clean():
    """Load, normalise, reject orphans/bad years, dedupe. Returns tables + reject log."""
    co = _read("companies", 1)
    co["id"] = co["id"].map(normalize_ticker)
    co["company_name"] = co["company_name"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    sec = _read("sectors", 0)
    sec["company_id"] = sec["company_id"].map(normalize_ticker)
    ids = set(co["id"])
    rejects, tables = [], {}
    for name in ("profitandloss", "balancesheet", "cashflow"):
        d = _read(name, 1)
        d["company_id"] = d["company_id"].map(normalize_ticker)
        d["raw_year"] = d["year"]
        d["year"] = d["raw_year"].map(normalize_year)
        for reason, mask in (("ORPHAN_TICKER", ~d["company_id"].isin(ids)),
                             ("PARSE_ERROR_YEAR", (d["year"] == PARSE_ERROR) & d["company_id"].isin(ids))):
            for _, r in d[mask].iterrows():
                rejects.append((name, r["company_id"], r["raw_year"], reason))
            d = d[~mask]
        before = len(d)
        d = d.drop_duplicates(["company_id", "year"], keep="last")
        for _ in range(before - len(d)):
            rejects.append((name, "-", "-", "DUPLICATE_DROPPED"))
        d["fy"] = d["year"].str[:4].astype(int)
        tables[name] = d.reset_index(drop=True)
    return co, sec, tables, pd.DataFrame(rejects, columns=["table", "company_id", "raw_year", "reason"])


def build():
    """Compute every KPI for every company-year; return (ratios_df, capital_df, edge_log_lines, reject_df)."""
    co, sec, T, rej = load_clean()
    pl, bs, cf = T["profitandloss"], T["balancesheet"], T["cashflow"]
    key = ["company_id", "year"]
    keys = pd.concat([pl[key], bs[key], cf[key]]).drop_duplicates()
    df = (keys.merge(pl.drop(columns=["id", "raw_year", "fy"]), on=key, how="left")
              .merge(bs.drop(columns=["id", "raw_year", "fy"]), on=key, how="left")
              .merge(cf.drop(columns=["id", "raw_year", "fy"]), on=key, how="left"))
    df = df.merge(co[["id", "company_name", "face_value"]].rename(columns={"id": "company_id"}), on="company_id", how="left")
    df = df.merge(sec[["company_id", "broad_sector"]], on="company_id", how="left")
    pl_keys = set(zip(pl["company_id"], pl["year"]))
    df["period_type"] = ["ANNUAL" if k in pl_keys else "PARTIAL" for k in zip(df["company_id"], df["year"])]
    df["is_financial"] = df["broad_sector"].eq("Financials")
    df["fy"] = df["year"].str[:4].astype(int)
    df = df.sort_values(["company_id", "year"]).reset_index(drop=True)
    log = []
    rows = []
    for cid, g in df.groupby("company_id", sort=False):
        ga = g[g["period_type"] == "ANNUAL"]
        series = {c: dict(zip(ga["fy"], ga[c])) for c in ("sales", "net_profit", "eps")}
        fcf_series = {}
        for _, r in g.iterrows():
            f = K.free_cash_flow(r["operating_activity"], r["investing_activity"])
            if f is not None:
                fcf_series[r["fy"]] = f
        ratios_hist = []
        for _, r in g.iterrows():
            o = {"company_id": cid, "year": r["year"], "company_name": r["company_name"],
                 "broad_sector": r["broad_sector"], "is_financial": bool(r["is_financial"]), "period_type": r["period_type"]}
            o["net_profit_margin_pct"] = R.net_profit_margin(r["net_profit"], r["sales"])
            o["operating_profit_margin_pct"] = R.operating_profit_margin(r["operating_profit"], r["sales"])
            calc_opm = o["operating_profit_margin_pct"]
            o["opm_mismatch_flag"] = R.opm_mismatch(calc_opm, r["opm_percentage"])
            if o["opm_mismatch_flag"]:
                log.append((cid, r["year"], "OPM_MISMATCH", f"computed {calc_opm:.1f} vs source {r['opm_percentage']}", "data source issue"))
            eb = R.ebit(r["operating_profit"], r["depreciation"])
            o["ebit_margin_pct"] = R.operating_profit_margin(eb, r["sales"])
            o["return_on_equity_pct"] = R.roe(r["net_profit"], r["equity_capital"], r["reserves"])
            if o["return_on_equity_pct"] is None and pd.notna(r["net_profit"]) and pd.notna(r["equity_capital"]):
                log.append((cid, r["year"], "NEGATIVE_EQUITY", "ROE set to None (equity+reserves <= 0)", "expected rule handling (not an anomaly)"))
            o["return_on_capital_employed_pct"] = R.roce(eb, r["equity_capital"], r["reserves"], r["borrowings"])
            o["return_on_assets_pct"] = R.roa(r["net_profit"], r["total_assets"])
            de = R.debt_to_equity(r["borrowings"], r["equity_capital"], r["reserves"])
            o["debt_to_equity"] = de
            o["high_leverage_flag"] = R.high_leverage_flag(de, r["is_financial"])
            icr = R.interest_coverage(r["operating_profit"], r["other_income"], r["interest"])
            o["interest_coverage"] = icr
            o["icr_label"] = R.icr_label(r["interest"])
            o["icr_warning_flag"] = R.icr_warning(icr)
            nd = R.net_debt(r["borrowings"], r["investments"])
            o["net_debt_cr"] = nd
            o["net_debt_to_ebitda"] = R.net_debt_to_ebitda(nd, r["operating_profit"])
            o["asset_turnover"] = R.asset_turnover(r["sales"], r["total_assets"])
            o["fixed_asset_turnover"] = R.fixed_asset_turnover(r["sales"], r["fixed_assets"])
            o["working_capital_days"] = R.working_capital_days(r["other_asset"], r["other_liabilities"], r["sales"])
            fcf = K.free_cash_flow(r["operating_activity"], r["investing_activity"])
            o["free_cash_flow_cr"] = fcf
            o["capex_cr"] = None if pd.isna(r["investing_activity"]) else abs(r["investing_activity"])
            o["capex_intensity_pct"] = K.capex_intensity(r["investing_activity"], r["sales"])
            o["capex_label"] = K.capex_label(o["capex_intensity_pct"])
            o["fcf_conversion_pct"] = K.fcf_conversion(fcf, r["operating_profit"])
            ratio = K.cfo_pat_ratio(r["operating_activity"], r["net_profit"])
            if ratio is not None:
                ratios_hist.append(ratio)
            last = ratios_hist[-5:]
            o["cfo_pat_ratio"] = ratio
            o["cfo_quality_ratio_5y_avg"] = float(np.mean(last)) if len(last) >= 3 else None
            o["cfo_quality_label"] = K.cfo_quality_label(o["cfo_quality_ratio_5y_avg"])
            o["earnings_per_share"] = r["eps"]
            o["book_value_per_share"] = R.book_value_per_share(r["equity_capital"], r["reserves"], r["face_value"])
            o["dividend_payout_ratio_pct"] = r["dividend_payout"]
            o["total_debt_cr"] = r["borrowings"]
            o["cash_from_operations_cr"] = r["operating_activity"]
            for label, col in (("revenue", "sales"), ("pat", "net_profit"), ("eps", "eps")):
                for n in (3, 5, 10):
                    v, f = C.window_cagr(series[col], r["fy"], n)
                    o[f"{label}_cagr_{n}yr"], o[f"{label}_cagr_{n}yr_flag"] = v, f
                    if f in ("TURNAROUND", "DECLINE_TO_LOSS", "BOTH_NEGATIVE", "ZERO_BASE"):
                        log.append((cid, r["year"], f"CAGR_{f}", f"{label} {n}yr", "expected rule handling (not an anomaly)"))
            v, f = C.window_cagr(fcf_series, r["fy"], 5)
            o["fcf_cagr_5yr"], o["fcf_cagr_5yr_flag"] = v, f
            o["pattern_label"] = K.allocation_pattern(r["operating_activity"], r["investing_activity"], r["financing_activity"], ratio)
            o["_cfo_sign"], o["_cfi_sign"], o["_cff_sign"] = (K.sign(r["operating_activity"]), K.sign(r["investing_activity"]), K.sign(r["financing_activity"]))
            if o["icr_label"] == "Debt Free":
                log.append((cid, r["year"], "DEBT_FREE_ICR", "interest = 0, ICR None, label Debt Free", "expected rule handling (not an anomaly)"))
            rows.append(o)
    fr = pd.DataFrame(rows)
    # sector-relative ROCE for Financials (Day 8 / Day 13)
    med = fr.groupby(["broad_sector", "year"])["return_on_capital_employed_pct"].transform("median")
    fr["roce_vs_sector_median"] = np.where(fr["is_financial"], fr["return_on_capital_employed_pct"] - med, np.nan)
    ann = fr["period_type"] == "ANNUAL"
    fr["composite_quality_score"] = np.nan
    fr.loc[ann, "composite_quality_score"] = Q.composite(fr[ann])
    cap = fr.loc[fr["pattern_label"].notna(), ["company_id", "year", "_cfo_sign", "_cfi_sign", "_cff_sign", "pattern_label"]]
    cap.columns = ["company_id", "year", "cfo_sign", "cfi_sign", "cff_sign", "pattern_label"]
    fr = fr.drop(columns=["_cfo_sign", "_cfi_sign", "_cff_sign"])
    # Day 13 cross-checks vs companies.xlsx
    latest = fr[fr["period_type"] == "ANNUAL"].sort_values("year").groupby("company_id").tail(1).set_index("company_id")
    for _, r in fr[(fr["return_on_equity_pct"].abs() > 200) | (fr["return_on_capital_employed_pct"].abs() > 200)].iterrows():
        log.append((r["company_id"], r["year"], "EXTREME_RETURN", f"ROE {r['return_on_equity_pct']} ROCE {r['return_on_capital_employed_pct']} (tiny equity base)", "data source issue"))
    for _, c in co.iterrows():
        if c["id"] not in latest.index:
            continue
        L = latest.loc[c["id"]]
        for mine, src, nm in (("return_on_capital_employed_pct", "roce_percentage", "ROCE"), ("return_on_equity_pct", "roe_percentage", "ROE")):
            a, b = L[mine], c[src]
            if pd.notna(a) and pd.notna(b) and abs(a - b) > 5:
                if abs(a) > 200:
                    cat = "data source issue (balance sheet scale inconsistent with P&L)"
                elif L["is_financial"] and nd_fin(nm):
                    cat = "formula discrepancy (bank/NBFC capital base differs)"
                elif nm == "ROE" and abs(b) < 2 and a > 5:
                    cat = "data source issue (source value implausibly low)"
                else:
                    cat = "version difference (source is a snapshot, engine uses latest FY)"
                log.append((c["id"], L["year"], f"{nm}_VS_SOURCE", f"engine {a:.2f} vs source {b:.2f}", cat))
    return fr, cap, log, rej, co, latest


def nd_fin(nm):
    """Helper: banks/NBFCs are expected to differ on ROCE only."""
    return nm == "ROCE"


def write_outputs():
    """Run everything and write DB, CSVs and the log."""
    fr, cap, log, rej, co, latest = build()
    OUT.mkdir(exist_ok=True)
    Path("data").mkdir(exist_ok=True)
    cap.to_csv(OUT / "capital_allocation.csv", index=False)
    rej.to_csv(OUT / "sprint2_input_rejects.csv", index=False)
    fr.to_csv(OUT / "financial_ratios.csv", index=False)
    with open(OUT / "ratio_edge_cases.log", "w") as fh:
        fh.write("company_id | year | rule | detail | category\n")
        for line in log:
            fh.write(" | ".join(str(x) for x in line) + "\n")
    with sqlite3.connect("data/nifty100.db") as conn:
        fr.assign(is_financial=fr["is_financial"].astype(int)).to_sql("financial_ratios", conn, if_exists="replace", index=False)
        cap.to_sql("capital_allocation", conn, if_exists="replace", index=False)
    return fr, cap, log, rej, co, latest


if __name__ == "__main__":
    fr, cap, log, rej, co, latest = write_outputs()
    print(len(fr), len(cap), len(log))
