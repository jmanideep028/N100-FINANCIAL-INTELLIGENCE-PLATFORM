"""Screener engine: YAML filters, composite quality score, presets."""
import numpy as np, pandas as pd, yaml

OPS = {"gt": lambda s, v: s > v, "gte": lambda s, v: s >= v, "lt": lambda s, v: s < v,
       "lte": lambda s, v: s <= v, "eq": lambda s, v: s == v}


def load_config(path: str = "config/screener_config.yaml") -> dict:
    """Load analyst-editable presets."""
    return yaml.safe_load(open(path))["presets"]


def apply_filters(df: pd.DataFrame, filters: list) -> pd.DataFrame:
    """Apply threshold filters; skip Financials for D/E; Debt Free ICR passes."""
    mask = pd.Series(True, index=df.index)
    for f in filters:
        m, op, v = f["metric"], f["op"], f["value"]
        ok = OPS[op](df[m], v).fillna(False)
        if m == "de" and op in ("lt", "lte") and f.get("carve_out", True):
            ok = ok | (df.broad_sector == "Financials")  # bank carve-out
        if m == "icr":
            ok = ok | (df.icr_label == "Debt Free")
        mask &= ok
    return df[mask]


def _scale(s: pd.Series, invert: bool = False) -> pd.Series:
    """Winsorise at P10/P90, scale 0-100."""
    lo, hi = s.quantile(0.1), s.quantile(0.9)
    c = s.clip(lo, hi)
    out = (c - lo) / (hi - lo) * 100 if hi > lo else pd.Series(50.0, index=s.index)
    return 100 - out if invert else out


def de_score(de: pd.Series, sector: pd.Series) -> pd.Series:
    """D/E: 0=100, .5=85, 1=70, 2=50, >=5=0 (interpolated); Financials neutral 50."""
    sc = np.interp(de.fillna(0), [0, 0.5, 1, 2, 5], [100, 85, 70, 50, 0])
    sc = np.where(de.isna(), np.nan, sc)
    return pd.Series(np.where(sector == "Financials", 50.0, sc), index=de.index)


def icr_score(icr: pd.Series, label: pd.Series) -> pd.Series:
    """ICR: >=10=100, 5=75, 3=50, <=1.5=0; Debt Free=100."""
    sc = np.interp(icr.fillna(0), [1.5, 3, 5, 10], [0, 50, 75, 100])
    return pd.Series(np.where(label == "Debt Free", 100.0, sc), index=icr.index)


def composite(df: pd.DataFrame) -> pd.DataFrame:
    """Add composite_score (universe) and composite_sector_rel (within sector, n>=5)."""
    d = df.copy()
    def build(ref):
        s = {}
        for c in ["roe", "roce", "npm", "cfo_pat_5y", "rev_cagr_5y", "pat_cagr_5y"]:
            s[c] = _scale(ref[c])
        # CAGR flags (Turnaround etc.) -> score 0
        s["pat_cagr_5y"] = s["pat_cagr_5y"].where(ref.pat_cagr_5y_flag == "OK", 0)
        s["rev_cagr_5y"] = s["rev_cagr_5y"].where(ref.rev_cagr_5y_flag == "OK", 0)
        s["fcf_cagr_5y"] = _scale(ref.fcf_cagr_5y).where(ref.fcf_cagr_5y_flag == "OK", 0)
        s["fcf_pos"] = (ref.fcf > 0) * 100.0
        s["de"] = de_score(ref.de, ref.broad_sector); s["icr"] = icr_score(ref.icr, ref.icr_label)
        W = {"roe": .15, "roce": .10, "npm": .10, "fcf_cagr_5y": .15, "cfo_pat_5y": .10, "fcf_pos": .05,
             "rev_cagr_5y": .10, "pat_cagr_5y": .10, "de": .10, "icr": .05}
        num = sum(w * s[k].fillna(0) for k, w in W.items()); den = sum(w * s[k].notna() for k, w in W.items())
        tot = (num / den).where(den >= 0.6)  # re-weight over available metrics; need >=60% weight present
        return tot, s
    d["composite_score"], parts = build(d)
    d["score_profitability"] = 0.15 * parts["roe"].fillna(0) + 0.10 * parts["roce"].fillna(0) + 0.10 * parts["npm"].fillna(0)
    d["score_cash"] = 0.15 * parts["fcf_cagr_5y"].fillna(0) + 0.10 * parts["cfo_pat_5y"].fillna(0) + 0.05 * parts["fcf_pos"]
    d["score_growth"] = 0.10 * parts["rev_cagr_5y"] + 0.10 * parts["pat_cagr_5y"]
    d["score_leverage"] = 0.10 * parts["de"].fillna(0) + 0.05 * parts["icr"].fillna(0)
    d["composite_sector_rel"] = d.composite_score
    for sec, g in d.groupby("broad_sector"):
        if len(g) >= 5:
            d.loc[g.index, "composite_sector_rel"] = build(g)[0]
    d["composite_score"] = d.composite_score.round(1); d["composite_sector_rel"] = d.composite_sector_rel.round(1)
    return d


def run_preset(df: pd.DataFrame, name: str, cfg: dict) -> pd.DataFrame:
    """Return sorted preset result."""
    return apply_filters(df, cfg[name]["filters"]).sort_values("composite_score", ascending=False)
