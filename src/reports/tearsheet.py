import io
import sqlite3
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

NAVY = colors.HexColor("#1F3864")
WIDTH = A4[0] - 3 * cm
STYLES = getSampleStyleSheet()
NOTES = {"LT": "Balance sheet in the source data duplicates LTIM; ratios are unreliable.",
         "SBIN": "Balance sheet is missing in the source data.",
         "PNB": "Equity in the source data looks too low; verify ROE."}
KPIS = [("ROE %", "return_on_equity_pct"), ("ROCE %", "return_on_capital_employed_pct"),
        ("Net margin %", "net_profit_margin_pct"), ("D/E", "debt_to_equity"),
        ("Revenue CAGR 5yr %", "revenue_cagr_5yr"), ("FCF (Cr)", "free_cash_flow_cr")]


def load() -> dict:
    """Read every table the reports need."""
    names = ["companies", "sectors", "profitandloss", "balancesheet", "cashflow"]
    with sqlite3.connect("data/nifty100.db") as c:
        data = {n: pd.read_sql(f"SELECT * FROM {n}", c) for n in names}
        data["ratios"] = pd.read_sql(
            "SELECT * FROM financial_ratios WHERE period_type='ANNUAL' ORDER BY year", c)
    data["pros_cons"] = pd.read_csv("output/pros_cons_generated.csv")
    return data


def fmt(value) -> str:
    """Format a number, or N/A."""
    v = pd.to_numeric(value, errors="coerce")
    return "N/A" if pd.isna(v) else f"{v:,.2f}"


def chart(fig, height: float, width: float = WIDTH) -> Image:
    """Turn a matplotlib figure into a PDF image."""
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=170)
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=width, height=height)


def axes(title: str, size: tuple):
    """Make a figure with a title."""
    fig, ax = plt.subplots(figsize=size)
    ax.set_title(title, fontsize=10)
    ax.tick_params(labelsize=7)
    return fig, ax


def table(rows: list, widths: list, header: bool = True) -> Table:
    """Table whose cells wrap."""
    cells = [[Paragraph(escape(str(v)), STYLES["BodyText"]) for v in r] for r in rows]
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E1F2")))
    return Table(cells, colWidths=widths, style=style, repeatRows=1 if header else 0)


def banner(title: str) -> Table:
    """Navy header bar."""
    style = STYLES["Title"].clone("banner", textColor=colors.white, fontSize=15)
    return Table([[Paragraph(escape(title), style)]], colWidths=[WIDTH],
                 style=[("BACKGROUND", (0, 0), (-1, -1), NAVY)])


def build(ticker: str, data: dict, path: Path) -> None:
    """Write the two-page tearsheet for one company."""
    name = " ".join(data["companies"].set_index("id").loc[ticker, "company_name"].split())
    r = data["ratios"].query("company_id == @ticker").tail(10)
    pick = {k: data[k].query("company_id == @ticker").sort_values("year")
            for k in ["profitandloss", "balancesheet", "cashflow"]}
    pl = pick["profitandloss"].tail(10)
    bs = pick["balancesheet"].tail(10)
    cf = pick["cashflow"].tail(1)
    story = [banner(f"{name} ({ticker})"), Spacer(1, 10)]

    last = r.iloc[-1]
    tiles = [Paragraph(f"{label}<br/><font size=15><b>{fmt(last[col])}</b></font>",
                       STYLES["BodyText"].clone("t", leading=18)) for label, col in KPIS]
    story += [Table([tiles[:3], tiles[3:]], colWidths=[WIDTH / 3] * 3,
                    style=[("GRID", (0, 0), (-1, -1), 0.5, NAVY),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]),
              Paragraph(f"Latest year: {last['year']}", STYLES["Italic"]), Spacer(1, 8)]

    pair = []
    for title, col in [("Revenue (Cr)", "sales"), ("Net profit (Cr)", "net_profit")]:
        fig, ax = axes(title, (3.6, 3))
        ax.bar(pl["year"].str[:4], pl[col], color="#1F3864")
        ax.tick_params(axis="x", rotation=60)
        pair.append(chart(fig, 6.8 * cm, WIDTH / 2))
    story.append(Table([pair], colWidths=[WIDTH / 2] * 2))

    fig, ax = axes("ROE and ROCE (%)", (7.4, 3.2))
    years = r["year"].str[:4]
    ax.plot(years, pd.to_numeric(r["return_on_equity_pct"], errors="coerce"), "o-", color="#1F3864")
    right = ax.twinx()
    right.plot(years, pd.to_numeric(r["return_on_capital_employed_pct"], errors="coerce"),
               "s--", color="#C55A11")
    right.tick_params(labelsize=7)
    ax.set_ylabel("ROE (solid)", fontsize=8)
    right.set_ylabel("ROCE (dashed)", fontsize=8)
    if pd.to_numeric(r["return_on_equity_pct"], errors="coerce").isna().all():
        ax.text(0.5, 0.5, "ROE and ROCE not available", ha="center", transform=ax.transAxes)
    story += [chart(fig, 7.6 * cm), PageBreak(), banner(f"{ticker}: balance sheet and cash flow")]

    fig, ax = axes("Balance sheet composition (Cr)", (7.4, 3))
    if bs.empty:
        ax.text(0.5, 0.5, "Balance sheet not available", ha="center")
    else:
        equity = bs["equity_capital"] + bs["reserves"].fillna(0)
        debt = bs["borrowings"].fillna(0)
        other = bs["other_liabilities"].fillna(0)
        x = bs["year"]
        ax.bar(x, equity, label="Equity", color="#1F3864")
        ax.bar(x, debt, bottom=equity, label="Borrowings", color="#C55A11")
        ax.bar(x, other, bottom=equity + debt, label="Other liabilities", color="#A5A5A5")
        ax.legend(fontsize=7)
        ax.tick_params(axis="x", rotation=45)
    story.append(chart(fig, 7 * cm))

    fig, ax = axes("Cash flow, latest year (Cr)", (7.4, 2.6))
    if cf.empty:
        ax.text(0.5, 0.5, "Cash flow not available", ha="center")
    else:
        row, running = cf.iloc[0], 0.0
        for label, col in [("CFO", "operating_activity"), ("CFI", "investing_activity"),
                           ("CFF", "financing_activity")]:
            v = float(row[col])
            ax.bar(label, v, bottom=running, color="#548235" if v >= 0 else "#C00000")
            running += v
        ax.bar("Net cash flow", float(row["net_cash_flow"]), color="#1F3864")
        ax.axhline(0, color="black", linewidth=0.6)
        ax.use_sticky_edges = False
        ax.margins(y=0.1)
        ax.autoscale_view()
        ax.set_title(f"Cash flow {row['year']} (Cr)", fontsize=10)
    story.append(chart(fig, 5.8 * cm))

    pc = data["pros_cons"].query("company_id == @ticker")
    for kind, title, color in [("pro", "Pros", "#548235"), ("con", "Cons", "#C00000")]:
        story.append(Paragraph(title, STYLES["Heading3"]))
        top = pc[pc["type"] == kind].sort_values("confidence_pct", ascending=False).head(4)
        for row in top.itertuples():
            tag = " (relative ranking only)" if row.rule_id.startswith("FALLBACK") else ""
            story.append(Paragraph(f"<font color='{color}'>\u25cf</font> {escape(row.text)}{tag}",
                                   STYLES["BodyText"]))
    badge = last["pattern_label"] if isinstance(last["pattern_label"], str) else "N/A"
    story += [Spacer(1, 8), Table([[f"Capital allocation: {badge}"]], style=[
        ("BACKGROUND", (0, 0), (-1, -1), NAVY), ("TEXTCOLOR", (0, 0), (-1, -1), colors.white)])]
    if ticker in NOTES:
        story.append(Paragraph(f"Data note: {NOTES[ticker]}", STYLES["Italic"]))
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                      topMargin=1.2 * cm, bottomMargin=1.2 * cm).build(story)


def run() -> None:
    """Build all tearsheets and log skipped companies."""
    data = load()
    out = Path("reports/tearsheets")
    out.mkdir(parents=True, exist_ok=True)
    skipped, done = [], 0
    for ticker in sorted(data["companies"]["id"]):
        years = data["ratios"].query("company_id == @ticker")["year"].nunique()
        if years < 3:
            skipped.append((ticker, years))
            continue
        build(ticker, data, out / f"{ticker}_tearsheet.pdf")
        done += 1
    pd.DataFrame(skipped, columns=["company_id", "years"]).to_csv(
        "output/skipped_tearsheets.csv", index=False)
    print("tearsheets:", done, "skipped:", [t for t, _ in skipped])


if __name__ == "__main__":
    run()
