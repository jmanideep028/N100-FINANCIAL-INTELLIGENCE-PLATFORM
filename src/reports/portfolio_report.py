from pathlib import Path

import matplotlib
import pandas as pd
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

from src.reports.tearsheet import KPIS, STYLES, banner, fmt, load


def arrow(new, old) -> str:
    """Up, down, or flat (within 2%) against the previous year."""
    new, old = pd.to_numeric(new, errors="coerce"), pd.to_numeric(old, errors="coerce")
    if pd.isna(new) or pd.isna(old):
        return "-"
    if abs(new - old) <= abs(old) * 0.02:
        return "\u2192"
    return "\u2191" if new > old else "\u2193"


def run() -> None:
    """Write one page per company in ticker order."""
    font = Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans.ttf"
    pdfmetrics.registerFont(TTFont("DejaVu", str(font)))
    data = load()
    names = data["companies"].set_index("id")["company_name"]
    sectors = data["sectors"].set_index("company_id")["broad_sector"]
    story = []
    for t in sorted(names.index):
        r = data["ratios"].query("company_id == @t").tail(2)
        story += [banner(f"{' '.join(names[t].split())} ({t})"), Spacer(1, 10),
                  Paragraph(f"Sector: {sectors.get(t, 'N/A')}", STYLES["Heading3"])]
        rows = [["KPI", "Latest", "Trend"]]
        for label, col in KPIS:
            new = r[col].iloc[-1] if len(r) else None
            old = r[col].iloc[-2] if len(r) > 1 else None
            rows.append([label, fmt(new), arrow(new, old)])
        story += [Table(rows, colWidths=[7 * cm, 5 * cm, 3 * cm], style=[
            ("GRID", (0, 0), (-1, -1), 0.5, "grey"), ("FONT", (0, 0), (-1, -1), "DejaVu", 11),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]),
            Paragraph("Arrows compare with the previous year; flat means within 2%. "
                      "For D/E an up arrow means more debt.", STYLES["Italic"]), PageBreak()]
    out = Path("reports/portfolio")
    out.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(out / "portfolio_summary.pdf")).build(story)
    print("portfolio pages:", len(names))


if __name__ == "__main__":
    run()
