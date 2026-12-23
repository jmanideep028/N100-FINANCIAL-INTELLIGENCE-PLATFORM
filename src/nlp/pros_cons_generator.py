import sqlite3

import pandas as pd


def streak(values: list, test) -> int:
    """Count how many latest values in a row pass the test."""
    n = 0
    for v in reversed(values):
        if pd.isna(v) or not test(v):
            break
        n += 1
    return n


def moves(values: list, up: bool) -> int:
    """Count latest year-on-year rises (up=True) or falls."""
    n = 0
    for new, old in zip(values[::-1], values[::-1][1:]):
        if pd.isna(new) or pd.isna(old) or not (new > old if up else new < old):
            break
        n += 1
    return n


def conf(extra: float) -> int:
    """Turn distance beyond a threshold (0 to 1) into a 65-95 confidence."""
    return int(65 + 30 * max(0.0, min(extra, 1.0)))


def rules(g: pd.DataFrame, div_yield: float, financial: bool):
    """Yield (type, rule_id, text, confidence) for one company."""
    x = g.iloc[-1]
    col = {c: g[c].tolist() for c in g.columns}
    roe, fcf, de = col["return_on_equity_pct"], col["free_cash_flow_cr"], col["debt_to_equity"]
    rev, pat = x["revenue_cagr_5yr"], x["pat_cagr_5yr"]
    opm, icr = x["operating_profit_margin_pct"], x["interest_coverage"]
    eps, free = x["eps_cagr_5yr"], x["icr_label"] == "Debt Free"

    n = streak(roe, lambda v: v > 20)
    if n >= 3:
        yield "pro", "P01", "Consistently high return on equity above 20% demonstrates exceptional capital efficiency", conf((n - 3) / 5)
    n = streak(fcf, lambda v: v > 0)
    if n >= 5:
        yield "pro", "P02", "Strong free cash flow generation over 5 years signals healthy business fundamentals", conf((n - 5) / 5)
    if x["debt_to_equity"] == 0:
        yield "pro", "P03", "Debt-free balance sheet provides financial flexibility and eliminates interest burden", 95
    if rev > 15:
        yield "pro", "P04", "Revenue growing at above 15% CAGR over 5 years reflects strong business momentum", conf((rev - 15) / 15)
    if opm > 25:
        yield "pro", "P05", "Operating profit margin above 25% indicates strong pricing power and cost discipline", conf((opm - 25) / 25)
    if pat > 20:
        yield "pro", "P06", "Net profit compounding at above 20% over 5 years creates significant shareholder value", conf((pat - 20) / 20)
    if free or icr > 10:
        yield "pro", "P07", "Very high interest coverage ratio reflects negligible financial stress from debt servicing", 95 if free else conf((icr - 10) / 20)
    if div_yield > 2 and fcf[-1] > 0:
        yield "pro", "P08", "Consistent dividend yield above 2% backed by positive free cash flow", conf((div_yield - 2) / 2)
    if eps > 15:
        yield "pro", "P09", "Earnings per share growing above 15% CAGR indicates strong earnings quality and compounding", conf((eps - 15) / 15)
    n = moves(roe, up=True)
    if n >= 3:
        yield "pro", "P10", "Return on equity improving for 3 consecutive years shows strengthening business quality", conf((n - 3) / 3)
    if pat > rev:
        yield "pro", "P11", "Revenue growing slower than profits shows improving operating leverage and scale benefits", conf((pat - rev) / 15)
    assets, debt = col["total_assets"], col["total_debt_cr"]
    if len(g) > 1 and assets[-1] > assets[-2] and debt[-1] < debt[-2]:
        yield "pro", "P12", "Growing asset base funded by internal accruals reflects self-sustaining growth", conf((debt[-2] - debt[-1]) / debt[-2])

    d = x["debt_to_equity"]
    if d > 2 and not financial:
        yield "con", "C01", f"Debt-to-equity ratio of {d:.2f} is elevated for a non-financial company and warrants monitoring", conf((d - 2) / 3)
    n = streak(fcf, lambda v: v < 0)
    if n >= 3:
        yield "con", "C02", "Free cash flow negative for 3 consecutive years raises concern about cash generation quality", conf((n - 3) / 3)
    n = moves(col["operating_profit_margin_pct"], up=False)
    if n >= 3:
        yield "con", "C03", "Operating margins declining for 3 consecutive years suggest pricing or cost pressure", conf((n - 3) / 3)
    if x["net_profit_margin_pct"] < 0:
        yield "con", "C04", "Company reported a net loss in the most recent financial year", 95
    n = moves(col["sales"], up=False)
    if n >= 2:
        yield "con", "C05", "Revenue contraction over 2 consecutive years indicates demand weakness or market share loss", conf((n - 2) / 3)
    if icr < 1.5 and not financial:
        yield "con", "C06", "Interest coverage ratio below 1.5x indicates the company is at risk of not meeting its debt obligations", conf((1.5 - icr) / 1.5)
    pay = x["dividend_payout_ratio_pct"]
    if pay > 100:
        yield "con", "C07", "Dividend payout ratio above 100% means the company is paying dividends from reserves, which is unsustainable", conf((pay - 100) / 100)
    n = moves(de, up=True)
    if n >= 3 and not financial:
        yield "con", "C08", "Rising debt-to-equity ratio over 3 years suggests increasing financial leverage risk", conf((n - 3) / 3)
    n = moves(col["earnings_per_share"], up=False)
    if n >= 3:
        yield "con", "C09", "Earnings per share declining for 3 consecutive years reflects deteriorating profitability", conf((n - 3) / 3)
    roce = x["return_on_capital_employed_pct"]
    if roce < 10 and not financial:
        yield "con", "C10", "Return on capital employed below 10% suggests the business is not generating sufficient returns on invested capital", conf((10 - roce) / 10)
    lev = x["net_debt_to_ebitda"]
    if lev > 3 and not financial:
        yield "con", "C11", "Net debt exceeding 3 times EBITDA is a high leverage ratio and limits financial flexibility", conf((lev - 3) / 3)
    if rev < 5:
        yield "con", "C12", "Revenue growing at below 5% over 5 years lags inflation and suggests limited business momentum", conf((5 - rev) / 10)


MEASURES = {"return_on_equity_pct": "return on equity",
            "net_profit_margin_pct": "net profit margin",
            "operating_profit_margin_pct": "operating margin",
            "revenue_cagr_5yr": "5-year revenue growth",
            "pat_cagr_5yr": "5-year profit growth"}


def fallback(r: pd.DataFrame, df: pd.DataFrame, ids: pd.Series) -> list:
    """Give a relative pro or con to companies that no rule covered."""
    latest = r.groupby("company_id").tail(1).set_index("company_id")[list(MEASURES)]
    ranks = latest.rank(pct=True) * 100
    rows = []
    for kind in ["pro", "con"]:
        for t in sorted(set(ids) - set(df[df["type"] == kind]["company_id"])):
            if t not in ranks.index or ranks.loc[t].isna().all():
                continue
            col = ranks.loc[t].idxmax() if kind == "pro" else ranks.loc[t].idxmin()
            side = "Strongest" if kind == "pro" else "Weakest"
            text = (f"{side} relative measure: {MEASURES[col]} of {latest.loc[t, col]:.1f}% "
                    f"(percentile {ranks.loc[t, col]:.0f} of 100 in this universe)")
            rows.append((t, kind, f"FALLBACK_{kind.upper()}", text, 61))
    return rows


def run() -> None:
    """Write output/pros_cons_generated.csv and report companies with gaps."""
    with sqlite3.connect("data/nifty100.db") as c:
        r = pd.read_sql("SELECT * FROM financial_ratios WHERE period_type='ANNUAL' ORDER BY year", c)
        pl = pd.read_sql("SELECT company_id, year, sales FROM profitandloss", c)
        bs = pd.read_sql("SELECT company_id, year, total_assets FROM balancesheet", c)
        mc = pd.read_sql("SELECT * FROM market_cap ORDER BY year", c)
        ids = pd.read_sql("SELECT id FROM companies ORDER BY id", c)["id"]
    r = r.merge(pl, on=["company_id", "year"], how="left").merge(bs, on=["company_id", "year"], how="left")
    text = {"company_id", "year", "company_name", "broad_sector", "icr_label"}
    for name in r.columns:
        if name not in text and not name.endswith(("_flag", "_label", "_type")):
            r[name] = pd.to_numeric(r[name], errors="coerce")
    yields = mc.groupby("company_id")["dividend_yield_pct"].last()
    out = []
    for t in ids:
        g = r[r["company_id"] == t]
        if g.empty:
            continue
        financial = g["broad_sector"].iloc[-1] == "Financials"
        out += [(t, *row) for row in rules(g, yields.get(t, 0), financial) if row[3] > 60]
    df = pd.DataFrame(out, columns=["company_id", "type", "rule_id", "text", "confidence_pct"])
    extra = pd.DataFrame(fallback(r, df, ids), columns=df.columns)
    df = pd.concat([df, extra]).sort_values(["company_id", "type", "rule_id"], ascending=[True, False, True])
    df.to_csv("output/pros_cons_generated.csv", index=False)
    for kind in ["pro", "con"]:
        gap = sorted(set(ids) - set(df[df["type"] == kind]["company_id"]))
        print(f"companies with no {kind}: {len(gap)} {gap}")
    print("rows:", len(df), "fallback rows:", len(extra))


if __name__ == "__main__":
    run()
