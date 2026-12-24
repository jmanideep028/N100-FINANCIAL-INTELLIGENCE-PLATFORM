from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from src.reports.tearsheet import STYLES, fmt, load, table

METRICS = [("ROE %", "return_on_equity_pct"), ("ROCE %", "return_on_capital_employed_pct"),
           ("NPM %", "net_profit_margin_pct"), ("OPM %", "operating_profit_margin_pct"),
           ("D/E", "debt_to_equity"), ("Rev CAGR 5y", "revenue_cagr_5yr"),
           ("PAT CAGR 5y", "pat_cagr_5yr"), ("FCF (Cr)", "free_cash_flow_cr")]


def run() -> None:
    """Write one PDF per broad sector."""
    data = load()
    out = Path("reports/sector")
    out.mkdir(parents=True, exist_ok=True)
    latest = data["ratios"].groupby("company_id").tail(1).set_index("company_id")
    for sector, group in data["sectors"].groupby("broad_sector"):
        ids = sorted(group["company_id"])
        d = latest.reindex(ids)[[c for _, c in METRICS]].apply(pd.to_numeric, errors="coerce")
        medians = [["Metric", "Sector median"]] + [[n, fmt(d[c].median())] for n, c in METRICS]
        rows = [["Company", *[n for n, _ in METRICS]]]
        rows += [[t, *[fmt(d.loc[t, c]) for _, c in METRICS]] for t in ids]
        story = [Paragraph(f"{sector} sector report ({len(ids)} companies)", STYLES["Title"]),
                 table(medians, [7 * cm, 5 * cm]), Spacer(1, 14),
                 table(rows, [3.8 * cm] + [2.8 * cm] * 8)]
        name = sector.replace(" ", "_").replace("/", "_")
        SimpleDocTemplate(str(out / f"{name}_report.pdf"), pagesize=landscape(A4),
                          leftMargin=1 * cm, rightMargin=1 * cm).build(story)
    print("sector reports:", len(list(out.glob("*.pdf"))))


if __name__ == "__main__":
    run()
