"""Build the latest-year feature table (Sprint 2 logic re-derived from raw files)."""
import glob, re
import numpy as np, pandas as pd

import os
from pathlib import Path

# Search these folders (relative to project root) for the Excel files
DATA_DIRS = [Path(os.environ.get("N100_DATA", "data"))]


def _f(name: str) -> str:
    """Find an Excel file named <name>.xlsx (or <anything>-<name>.xlsx) under the data folder."""
    for base in DATA_DIRS:
        for p in base.rglob("*.xlsx"):
            if p.stem == name or p.stem.endswith("-" + name):
                return str(p)
    raise FileNotFoundError(f"{name}.xlsx not found under {[str(d) for d in DATA_DIRS]}")
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
LOG = []





def norm_ticker(s: pd.Series) -> pd.Series:
    """Strip, upper-case, fix known typos."""
    return s.astype(str).str.strip().str.upper().replace({"AGTL": "ATGL"})

def norm_year(v) -> str | None:
    """Convert raw year labels to YYYY-MM; None if unparseable."""
    s = str(v).strip()
    m = re.match(r"^([A-Za-z]{3})[a-z]*[\s-]+(\d{2,4})$", s)
    if m and m[1].title() in MON:
        y = int(m[2]); y = y + 2000 if y < 100 else y
        return f"{y}-{MON[m[1].title()]:02d}"
    if re.match(r"^\d{4}$", s):
        return f"{s}-03"
    return None


def cagr(series: dict, y: int, n: int):
    """CAGR over n years ending y with the 6 edge-case flags."""
    end, start = series.get(y), series.get(y - n)
    if end is None or start is None or pd.isna(end) or pd.isna(start):
        return np.nan, "INSUFFICIENT"
    if start == 0: return np.nan, "ZERO_BASE"
    if start > 0 and end > 0: return ((end / start) ** (1 / n) - 1) * 100, "OK"
    if start > 0 and end <= 0: return np.nan, "DECLINE_TO_LOSS"
    if start < 0 and end > 0: return np.nan, "TURNAROUND"
    return np.nan, "BOTH_NEGATIVE"


def load_core():
    """Load, normalise, dedupe, FK-filter and merge P&L, BS, CF."""
    co = pd.read_excel(_f("companies"), header=1); co["id"] = norm_ticker(co.id)
    co["company_name"] = co.company_name.astype(str).str.replace("\n", " ").str.strip()
    ids = set(co.id)
    out = {}
    for k in ["profitandloss", "balancesheet", "cashflow"]:
        d = pd.read_excel(_f(k), header=1); d["company_id"] = norm_ticker(d.company_id)
        n0 = len(d)
        d["ym"] = d.year.map(norm_year)
        bad = d.ym.isna().sum(); d = d[d.ym.notna()]
        orph = (~d.company_id.isin(ids)).sum(); d = d[d.company_id.isin(ids)]
        d = d.sort_values(["company_id", "ym"])
        d["Y"] = d.ym.str[:4].astype(int)
        key = ["company_id", "Y" if k == "profitandloss" else "ym"]
        dup = d.duplicated(key).sum()
        d = d.drop_duplicates(key, keep="last")
        LOG.append(dict(table=k, rows_in=n0, bad_year=bad, orphans=orph, dupes=dup, rows_out=len(d)))
        out[k] = d
    return co, out["profitandloss"], out["balancesheet"], out["cashflow"]


def build():
    """Return (feature table at latest year, long ratio history, companies)."""
    co, pl, bs, cf = load_core()
    sec = pd.read_excel(_f("sectors"), header=0); sec["company_id"] = norm_ticker(sec.company_id)
    mc = pd.read_excel(_f("market_cap"), header=0); mc["company_id"] = norm_ticker(mc.company_id)
    m = pl.drop(columns=["id"]).merge(bs.drop(columns=["id", "year", "Y"]), on=["company_id", "ym"], how="left") \
          .merge(cf.drop(columns=["id", "year", "Y"]), on=["company_id", "ym"], how="left")
    m = m.merge(sec[["company_id", "broad_sector", "sub_sector"]], on="company_id", how="left")
    eq = m.equity_capital + m.reserves
    ebit = m.operating_profit - m.depreciation
    m["equity"] = eq
    m["npm"] = np.where(m.sales != 0, m.net_profit / m.sales * 100, np.nan)
    m["opm"] = np.where(m.sales != 0, m.operating_profit / m.sales * 100, np.nan)
    m["roe"] = np.where(eq > 0, m.net_profit / eq * 100, np.nan)
    m["roce"] = np.where((eq + m.borrowings) > 0, ebit / (eq + m.borrowings) * 100, np.nan)
    m["data_flag"] = np.where(m.roe > 100, "SUSPECT_EQUITY", np.where(eq.isna(), "MISSING_EQUITY", ""))
    m.loc[m.roe > 100, "roe"] = np.nan  # plausibility cap: ROE>100% = equity data anomaly
    m.loc[m.roce > 100, "roce"] = np.nan
    m["de"] = np.where(m.borrowings == 0, 0.0, np.where(eq > 0, m.borrowings / eq, np.nan))
    m["icr"] = np.where(m.interest > 0, (m.operating_profit + m.other_income) / m.interest, np.nan)
    m["icr_label"] = np.where(m.interest == 0, "Debt Free", "")
    m["fcf"] = m.operating_activity + m.investing_activity
    m["cfo_pat"] = np.where(m.net_profit != 0, m.operating_activity / m.net_profit, np.nan)
    m["asset_turnover"] = np.where(m.total_assets > 0, m.sales / m.total_assets, np.nan)
    m["payout"] = m.dividend_payout
    rows = []
    for cid, g in m.groupby("company_id"):
        g = g.sort_values("Y"); y = int(g.Y.max())
        last = g[g.Y == y].iloc[0]; prev = g[g.Y == y - 1]
        r = last.to_dict(); r["latest_year"] = y; r["n_years"] = len(g)
        S = {k: dict(zip(g.Y, g[c])) for k, c in [("rev", "sales"), ("pat", "net_profit"), ("eps", "eps"), ("fcf", "fcf")]}
        for k, nm in [("rev", "rev"), ("pat", "pat"), ("eps", "eps")]:
            for n in (3, 5):
                r[f"{nm}_cagr_{n}y"], r[f"{nm}_cagr_{n}y_flag"] = cagr(S[k], y, n)
        r["fcf_cagr_5y"], r["fcf_cagr_5y_flag"] = cagr(S["fcf"], y, 5)
        r["cfo_pat_5y"] = g.tail(5).cfo_pat.mean()
        r["de_declining"] = int(len(prev) == 1 and pd.notna(prev.de.iloc[0]) and pd.notna(last.de) and last.de < prev.de.iloc[0])
        r["de_prev"] = prev.de.iloc[0] if len(prev) else np.nan
        rows.append(r)
    f = pd.DataFrame(rows).merge(co[["id", "company_name"]], left_on="company_id", right_on="id", how="right", suffixes=("", "_co"))
    f = f.drop(columns=["company_id"], errors="ignore")
    f["company_id"] = f["id"]
    mm = mc[mc.year == 2024].set_index("company_id")
    f["pe"] = f.company_id.map(mm.pe_ratio); f["pb"] = f.company_id.map(mm.pb_ratio)
    f["div_yield"] = f.company_id.map(mm.dividend_yield_pct); f["mcap"] = f.company_id.map(mm.market_cap_crore)
    f["ev_ebitda"] = f.company_id.map(mm.ev_ebitda)
    f = f.merge(sec[["company_id", "broad_sector", "sub_sector"]].rename(columns={"broad_sector": "bs2", "sub_sector": "ss2"}), on="company_id", how="left")
    f["broad_sector"], f["sub_sector"] = f.bs2, f.ss2
    return f.drop(columns=["bs2", "ss2", "id", "id_co"], errors="ignore"), m, co
