import sqlite3

import pandas as pd


def run() -> None:
    """Write the cash flow intelligence, distress and pattern change files."""
    with sqlite3.connect("data/nifty100.db") as c:
        r = pd.read_sql("SELECT * FROM financial_ratios WHERE period_type='ANNUAL' ORDER BY year", c)
        cf = pd.read_sql("SELECT * FROM cashflow ORDER BY year", c)
        bs = pd.read_sql("SELECT company_id, year, borrowings FROM balancesheet ORDER BY year", c)
        pl = pd.read_sql("SELECT company_id, year, net_profit FROM profitandloss ORDER BY year", c)
        co = pd.read_sql("SELECT company_id, broad_sector AS sector FROM sectors", c)
        ids = pd.read_sql("SELECT id AS company_id FROM companies ORDER BY id", c)

    last = r.groupby("company_id").tail(1).set_index("company_id")
    out = ids.merge(co, on="company_id", how="left")
    for new, old in [("cfo_quality_score", "cfo_quality_ratio_5y_avg"),
                     ("cfo_quality_label", "cfo_quality_label"),
                     ("capex_intensity_pct", "capex_intensity_pct"),
                     ("capex_label", "capex_label"), ("fcf_cagr_5yr", "fcf_cagr_5yr"),
                     ("fcf_conversion_pct", "fcf_conversion_pct"),
                     ("capital_allocation_label", "pattern_label")]:
        out[new] = out["company_id"].map(last[old])

    flow = cf.groupby("company_id").tail(1).set_index("company_id")
    distress = flow[(flow["operating_activity"] < 0) & (flow["financing_activity"] > 0)]
    debt = bs.merge(cf[["company_id", "year", "financing_activity"]], on=["company_id", "year"])
    debt["prev"] = debt.groupby("company_id")["borrowings"].shift()
    d = debt.groupby("company_id").tail(1)
    paying = d[(d["financing_activity"] < 0) & (d["borrowings"] < d["prev"])]["company_id"]
    out["distress_flag"] = out["company_id"].isin(distress.index)
    out["deleveraging_flag"] = out["company_id"].isin(paying)
    cols = ["company_id", "sector", "cfo_quality_score", "cfo_quality_label",
            "capex_intensity_pct", "capex_label", "fcf_cagr_5yr", "fcf_conversion_pct",
            "distress_flag", "deleveraging_flag", "capital_allocation_label"]
    out[cols].to_excel("output/cashflow_intelligence.xlsx", index=False)

    alerts = distress[["year", "operating_activity", "financing_activity"]].reset_index()
    profit = pl.groupby("company_id")["net_profit"].last()
    alerts["latest_net_profit"] = alerts["company_id"].map(profit)
    alerts.to_csv("output/distress_alerts.csv", index=False)

    cap = pd.read_csv("output/capital_allocation.csv").sort_values(["company_id", "year"])
    cap["previous_pattern"] = cap.groupby("company_id")["pattern_label"].shift()
    changed = cap[cap["previous_pattern"].notna() & (cap["pattern_label"] != cap["previous_pattern"])]
    changed[["company_id", "year", "previous_pattern", "pattern_label"]].to_csv(
        "output/pattern_changes.csv", index=False)

    print("rows:", len(out), "| distress:", len(alerts), "| deleveraging:",
          int(out["deleveraging_flag"].sum()), "| pattern changes:", len(changed))
    print("missing values:", out[cols].isna().sum()[lambda s: s > 0].to_dict())
    print("latest patterns:", cap.groupby("company_id").tail(1)["pattern_label"].value_counts().to_dict())


if __name__ == "__main__":
    run()
