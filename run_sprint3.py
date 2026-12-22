"""Run Sprint 3 end to end: DB tables, screener_output.xlsx, peer_comparison.xlsx, radar charts."""
import sqlite3, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter as L
from src.analytics.features import build, LOG
from src.analytics.peer import load_peers, peer_percentiles, METRICS, peer_lookup
from src.screener.engine import load_config, run_preset, composite, _scale, OPS

GREEN, RED, AMBER, YEL = [PatternFill("solid", fgColor=c) for c in ("C6EFCE", "FFC7CE", "FFD966", "FFEB9C")]
HDR = PatternFill("solid", fgColor="1F3864"); ARIAL = Font(name="Arial", size=10)
f, hist, co = build(); d = composite(f); cfg = load_config(); peers = load_peers()
KPI = [("roe", "ROE %"), ("roce", "ROCE %"), ("npm", "NPM %"), ("opm", "OPM %"), ("de", "D/E"), ("icr", "ICR"),
       ("fcf", "FCF (Cr)"), ("rev_cagr_3y", "Rev CAGR 3y %"), ("rev_cagr_5y", "Rev CAGR 5y %"), ("pat_cagr_5y", "PAT CAGR 5y %"),
       ("eps_cagr_5y", "EPS CAGR 5y %"), ("asset_turnover", "Asset Turnover"), ("cfo_pat_5y", "CFO/PAT 5y"),
       ("payout", "Div Payout %"), ("sales", "Sales (Cr)"), ("net_profit", "Net Profit (Cr)"), ("pe", "P/E (SIM)"),
       ("pb", "P/B (SIM)"), ("div_yield", "Div Yield % (SIM)"), ("mcap", "Mkt Cap Cr (SIM)")]
assert len(KPI) == 20

# ---------- SQLite ----------
con = sqlite3.connect("data/nifty100.db")
cols = ["company_id", "latest_year", "broad_sector", "sub_sector"] + [k for k, _ in KPI] + ["icr_label", "composite_score", "composite_sector_rel"]
d[cols].to_sql("financial_ratios_latest", con, if_exists="replace", index=False)
pp = peer_percentiles(d, peers); pp.to_sql("peer_percentiles", con, if_exists="replace", index=False)
con.close()

# ---------- screener_output.xlsx ----------
def label_filters(fl): return ", ".join(f"{x['metric']} {x['op']} {x['value']}" for x in fl)
wb = Workbook(); wb.remove(wb.active); counts = {}
for name, c in cfg.items():
    r = run_preset(d, name, cfg); counts[name] = len(r)
    ws = wb.create_sheet(name[:31])
    heads = ["Rank", "company_id", "Company", "Sector", "Composite", "Sector-rel"] + [h for _, h in KPI]
    ws.append([f"{name} — {'ADJUSTED thresholds' if c.get('adjusted') else 'spec thresholds'}: {label_filters(c['filters'])}  |  P/E, P/B, Yield, Mkt Cap are SIMULATED"])
    ws.append(heads)
    for i, (_, row) in enumerate(r.iterrows(), 1):
        vals = [i, row.company_id, row.company_name, row.broad_sector, row.composite_score, row.composite_sector_rel]
        for k, _ in KPI:
            v = row[k]; vals.append("Debt Free" if k == "icr" and row.icr_label == "Debt Free" else (None if pd.isna(v) else round(float(v), 2)))
        ws.append(vals)
        fm = {x["metric"]: x for x in c["filters"]}
        for j, (k, _) in enumerate(KPI, 7):
            if k in fm:
                ok = bool(OPS[fm[k]["op"]](pd.Series([row[k]]), fm[k]["value"]).iloc[0]) or (k == "de" and row.broad_sector == "Financials" and fm[k].get("carve_out", True))
                ws.cell(i + 2, j).fill = GREEN if ok else RED
    ws.cell(1, 1).font = Font(name="Arial", bold=True, size=10)
    for j in range(1, len(heads) + 1):
        h = ws.cell(2, j); h.fill = HDR; h.font = Font(name="Arial", bold=True, color="FFFFFF", size=9)
        h.alignment = Alignment(wrap_text=True, horizontal="center"); ws.column_dimensions[L(j)].width = 28 if j == 3 else 13
    ws.freeze_panes = "D3"
wb.save("output/screener_output.xlsx")

# ---------- peer_comparison.xlsx ----------
PM = list(METRICS)
extra = [k for k, _ in KPI if k not in PM][:10]
cmp_cols = PM + extra; names = dict(KPI); names["composite_score"] = "Composite"
wb = Workbook(); wb.remove(wb.active)
for grp, g in peers.groupby("peer_group_name", sort=False):
    ws = wb.create_sheet(grp[:31]); x = d[d.company_id.isin(g.company_id)].merge(g[["company_id", "is_benchmark"]], on="company_id")
    x = x.sort_values("composite_score", ascending=False)
    heads = ["company_id", "company_name"] + [names.get(k, k) for k in cmp_cols] + [f"{names.get(k, METRICS.get(k, k))} pctile" for k in PM]
    ws.append(heads); P = pp[pp.peer_group_name == grp]
    for _, row in x.iterrows():
        vals = [row.company_id, row.company_name] + [None if pd.isna(row[k]) else round(float(row[k]), 2) for k in cmp_cols]
        for m in PM:
            q = P[(P.company_id == row.company_id) & (P.metric == m)].percentile_rank
            vals.append(None if q.empty or pd.isna(q.iloc[0]) else round(float(q.iloc[0]), 3))
        ws.append(vals); rr = ws.max_row
        if str(row.is_benchmark).lower() == "true":
            for j in range(1, len(heads) + 1): ws.cell(rr, j).fill = AMBER
        for j in range(3 + len(cmp_cols), len(heads) + 1):
            v = ws.cell(rr, j).value
            if v is not None and str(row.is_benchmark).lower() != "true":
                ws.cell(rr, j).fill = GREEN if v >= 0.75 else (RED if v <= 0.25 else YEL)
    n = ws.max_row; ws.append(["", "Peer group median"] + [f"=MEDIAN({L(j)}2:{L(j)}{n})" for j in range(3, len(heads) + 1)])
    for j in range(1, len(heads) + 1):
        h = ws.cell(1, j); h.fill = HDR; h.font = Font(name="Arial", bold=True, color="FFFFFF", size=9); h.alignment = Alignment(wrap_text=True)
        ws.column_dimensions[L(j)].width = 30 if j == 2 else 12; ws.cell(n + 1, j).font = Font(name="Arial", bold=True)
    ws.freeze_panes = "C2"
wb.save("output/peer_comparison.xlsx")

# ---------- radar charts ----------
AX = ["roe", "roce", "npm", "de", "fcf", "pat_cagr_5y", "rev_cagr_5y", "composite_score"]
LB = ["ROE", "ROCE", "NPM", "D/E\n(low=good)", "FCF", "PAT CAGR\n5y", "Rev CAGR\n5y", "Composite"]
S = pd.DataFrame({k: (d[k] if k == "composite_score" else _scale(d[k], invert=(k == "de"))) for k in AX}).fillna(0)
S.index = d.company_id; ang = np.linspace(0, 2 * np.pi, len(AX), endpoint=False).tolist(); ang += ang[:1]
gmap = peers.groupby("company_id").peer_group_name.first(); made = 0
for cid in S.index:
    v = S.loc[cid].tolist(); v += v[:1]
    if cid in gmap.index:
        members = peers[peers.peer_group_name == gmap[cid]].company_id; ref = S.loc[S.index.isin(members)].mean().tolist(); lab = f"{gmap[cid]} avg"
    else:
        ref = S.mean().tolist(); lab = "Nifty 100 avg"
    ref += ref[:1]
    fig = plt.figure(figsize=(6, 6)); ax = plt.subplot(111, polar=True)
    ax.plot(ang, v, color="#1F3864", lw=2); ax.fill(ang, v, color="#1F3864", alpha=0.3, label=cid)
    ax.plot(ang, ref, "--", color="#C55A11", lw=2, label=lab)
    ax.set_xticks(ang[:-1]); ax.set_xticklabels(LB, fontsize=10); ax.set_ylim(0, 100); ax.set_yticks([25, 50, 75]); ax.tick_params(axis="y", labelsize=8)
    ttl = cid + (" — peer group: " + gmap[cid] if cid in gmap.index else " — " + peer_lookup(cid, peers) + " (vs Nifty 100)")
    ax.set_title(ttl, fontsize=11, pad=22); ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.12), fontsize=9)
    fig.savefig(f"reports/radar_charts/{cid.replace('&', 'and')}_radar.png", dpi=110, bbox_inches="tight"); plt.close(fig); made += 1

pd.DataFrame(LOG).to_csv("output/sprint3_load_log.csv", index=False)
d.to_csv("output/features_latest.csv", index=False)
print("counts", counts, "radar", made, "pp rows", len(pp))
