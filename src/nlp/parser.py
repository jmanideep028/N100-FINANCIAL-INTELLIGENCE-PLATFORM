import re
import sqlite3

import pandas as pd

PATTERN = re.compile(r"(\d+)\s*Years?:?\s*(-?[\d.]+)%")
FIELDS = ["compounded_sales_growth", "compounded_profit_growth",
          "stock_price_cagr", "roe"]
COMPUTED = {"compounded_sales_growth": "revenue_cagr",
            "compounded_profit_growth": "pat_cagr"}


def run() -> None:
    """Parse analysis text and compare growth with computed values."""
    with sqlite3.connect("data/nifty100.db") as c:
        a = pd.read_sql("SELECT * FROM analysis", c)
        r = pd.read_sql("SELECT * FROM financial_ratios ORDER BY year", c)
    good, bad = [], []
    for row in a.to_dict("records"):
        for field in FIELDS:
            found = PATTERN.search(str(row[field]))
            if found:
                good.append((row["company_id"], field, int(found[1]), float(found[2])))
            else:
                bad.append((row["company_id"], field, row[field]))
    cols = ["company_id", "metric_type", "period_years", "value_pct"]
    parsed = pd.DataFrame(good, columns=cols)
    parsed.to_csv("output/analysis_parsed.csv", index=False)
    pd.DataFrame(bad, columns=["company_id", "field", "text"]).to_csv(
        "output/parse_failures.csv", index=False)

    checks = []
    for p in parsed.itertuples():
        col = f"{COMPUTED.get(p.metric_type)}_{p.period_years}yr"
        if col not in r:
            continue
        values = r.loc[r["company_id"] == p.company_id, col].dropna()
        if values.empty:
            continue
        diff = values.iloc[-1] - p.value_pct
        checks.append((p.company_id, p.metric_type, p.period_years, p.value_pct,
                       values.iloc[-1], abs(diff) > 5))
    cv = pd.DataFrame(checks, columns=[*cols, "computed_pct", "review"])
    cv.to_csv("output/cross_validation.csv", index=False)
    print("parsed:", len(parsed), "failed:", len(bad),
          "compared:", len(cv), "to review:", int(cv["review"].sum()))


if __name__ == "__main__":
    run()
