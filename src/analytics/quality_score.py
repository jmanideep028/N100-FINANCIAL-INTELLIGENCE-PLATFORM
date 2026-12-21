"""Composite quality score 0-100 (Sprint 3 Day 17 weights, computed here so the column is populated)."""
from __future__ import annotations

import numpy as np
import pandas as pd

W = {"roe": 15, "roce": 10, "npm": 10, "fcf_cagr": 15, "cfo_pat": 10, "fcf_pos": 5,
     "rev_cagr": 10, "pat_cagr": 10, "de": 10, "icr": 5}
BAD_FLAGS = {"TURNAROUND", "DECLINE_TO_LOSS", "BOTH_NEGATIVE", "ZERO_BASE"}


def interp(x, points):
    """Piecewise-linear interpolation; clamps outside the range."""
    xs, ys = zip(*points)
    return float(np.interp(x, xs, ys))


def de_score(de):
    """D/E: 0=100, 0.5=85, 1=70, 2=50, 5+=0."""
    return None if de is None or pd.isna(de) else interp(de, [(0, 100), (0.5, 85), (1, 70), (2, 50), (5, 0)])


def icr_score(icr, label):
    """ICR: Debt Free=100, >=10=100, 5=75, 3=50, <=1.5=0."""
    if label == "Debt Free":
        return 100.0
    return None if icr is None or pd.isna(icr) else interp(icr, [(1.5, 0), (3, 50), (5, 75), (10, 100)])


def winsor_scale(series: pd.Series) -> pd.Series:
    """Cap at P10/P90 then scale to 0-100."""
    s = series.astype(float)
    ok = s.dropna()
    if len(ok) < 5:
        return s * np.nan
    lo, hi = np.percentile(ok, 10), np.percentile(ok, 90)
    if hi == lo:
        return s.where(s.isna(), 50.0)
    return ((s.clip(lo, hi) - lo) / (hi - lo)) * 100


def cagr_component(value_scaled, flag):
    """Flagged CAGRs (turnaround etc.) score 0; INSUFFICIENT/None stay missing."""
    if flag in BAD_FLAGS:
        return 0.0
    return value_scaled


def composite(df: pd.DataFrame) -> pd.Series:
    """Weighted composite over available components (weights renormalised); Financials skip D/E and ICR."""
    out = pd.Series(np.nan, index=df.index)
    for _, grp in df.groupby("year"):
        pool = grp if grp["return_on_equity_pct"].notna().sum() >= 10 else df
        comp = pd.DataFrame(index=grp.index)
        for key, col in [("roe", "return_on_equity_pct"), ("roce", "return_on_capital_employed_pct"),
                         ("npm", "net_profit_margin_pct"), ("cfo_pat", "cfo_quality_ratio_5y_avg")]:
            comp[key] = winsor_scale(pool[col]).reindex(grp.index)
        for key, col, flg in [("fcf_cagr", "fcf_cagr_5yr", "fcf_cagr_5yr_flag"),
                              ("rev_cagr", "revenue_cagr_5yr", "revenue_cagr_5yr_flag"),
                              ("pat_cagr", "pat_cagr_5yr", "pat_cagr_5yr_flag")]:
            sc = winsor_scale(pool[col]).reindex(grp.index)
            comp[key] = [cagr_component(v, f) for v, f in zip(sc, grp[flg])]
        comp["fcf_pos"] = np.where(grp["free_cash_flow_cr"].isna(), np.nan, np.where(grp["free_cash_flow_cr"] > 0, 100.0, 0.0))
        fin = grp["is_financial"].astype(bool)
        comp["de"] = [np.nan if f else de_score(d) for f, d in zip(fin, grp["debt_to_equity"])]
        comp["icr"] = [np.nan if f else icr_score(i, l) for f, i, l in zip(fin, grp["interest_coverage"], grp["icr_label"])]
        w = pd.Series(W)
        avail = comp.notna()
        num = (comp.fillna(0) * w).sum(axis=1)
        den = (avail * w).sum(axis=1)
        score = num / den
        score[~(avail["roe"] | avail["roce"])] = np.nan
        out.loc[grp.index] = score
    return out.round(2)
