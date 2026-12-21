"""Peer percentile rankings (PERCENT_RANK) for 11 peer groups x 10 metrics."""
import glob
import pandas as pd
from src.analytics.features import norm_ticker, _f

METRICS = {"roe": "ROE", "roce": "ROCE", "npm": "Net Profit Margin", "de": "D/E (inverse)", "fcf": "FCF",
           "pat_cagr_5y": "PAT CAGR 5y", "rev_cagr_5y": "Revenue CAGR 5y", "eps_cagr_5y": "EPS CAGR 5y",
           "icr": "Interest Coverage", "asset_turnover": "Asset Turnover"}


def load_peers() -> pd.DataFrame:
    """Load peer_groups.xlsx (header=0 for supplementary files)."""
    p = pd.read_excel(_f("peer_groups"), header=0)
    p["company_id"] = norm_ticker(p.company_id)
    return p


def percent_rank(s: pd.Series) -> pd.Series:
    """PERCENT_RANK: (rank-1)/(n-1) using min-rank; NaN stays NaN."""
    v = s.dropna()
    if len(v) < 2:
        return pd.Series(0.5, index=v.index).reindex(s.index)
    return ((v.rank(method="min") - 1) / (len(v) - 1)).reindex(s.index)


def peer_percentiles(f: pd.DataFrame, peers: pd.DataFrame) -> pd.DataFrame:
    """Long table: company_id, peer_group_name, metric, value, percentile_rank, year."""
    out = []
    d = f.copy()
    d["icr_rank"] = d.icr.where(d.icr_label != "Debt Free", 1e9)  # Debt Free = infinity
    for grp, g in peers.groupby("peer_group_name"):
        x = d[d.company_id.isin(g.company_id)]
        for m in METRICS:
            col = "icr_rank" if m == "icr" else m
            pr = percent_rank(x[col])
            if m == "de":
                pr = 1 - pr
            for idx in x.index:
                out.append(dict(company_id=x.at[idx, "company_id"], peer_group_name=grp, metric=m,
                                value=x.at[idx, m], percentile_rank=pr[idx], year=int(x.at[idx, "latest_year"])))
    return pd.DataFrame(out)


def peer_lookup(company_id: str, peers: pd.DataFrame) -> str:
    """Return group name or friendly message (never raises)."""
    r = peers[peers.company_id == company_id.strip().upper()]
    return r.peer_group_name.iloc[0] if len(r) else "No peer group assigned"
