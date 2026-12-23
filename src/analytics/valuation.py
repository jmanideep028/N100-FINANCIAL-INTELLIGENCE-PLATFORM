import sqlite3

import numpy as np
import pandas as pd


def run() -> None:
    """Create the valuation summary and flags files (SIMULATED market data)."""
    with sqlite3.connect("data/nifty100.db") as c:
        co = pd.read_sql("SELECT id AS company_id, company_name FROM companies", c)
        sec = pd.read_sql("SELECT company_id, broad_sector AS sector FROM sectors", c)
        fr = pd.read_sql("SELECT company_id, year, free_cash_flow_cr "
                         "FROM financial_ratios ORDER BY year", c)
        m = pd.read_sql("SELECT * FROM market_cap ORDER BY year", c)
    med5 = m.groupby("company_id").tail(5).groupby("company_id")["pe_ratio"].median()
    latest = m[m["year"] == m["year"].max()]
    fr = fr.dropna(subset=["free_cash_flow_cr"])
    fr["year"] = fr["year"].str[:4].astype(int)
    fr = fr.drop_duplicates(["company_id", "year"], keep="last")

    df = (co.merge(sec, on="company_id", how="left")
            .merge(latest, on="company_id", how="left")
            .merge(fr, on=["company_id", "year"], how="left"))
    df["FCF_yield_pct"] = df["free_cash_flow_cr"] / df["market_cap_crore"] * 100
    df["5yr_median_PE"] = df["company_id"].map(med5)
    smed = df.groupby("sector")["pe_ratio"].transform("median")
    df["PE_vs_sector_median_pct"] = (df["pe_ratio"] / smed - 1) * 100
    df["flag"] = np.select(
        [df["pe_ratio"].isna(), df["pe_ratio"] > smed * 1.5,
         df["pe_ratio"] < smed * 0.7],
        ["N/A", "Caution", "Discount"], default="Fair")

    df = df.rename(columns={"pe_ratio": "P/E", "pb_ratio": "P/B",
                            "ev_ebitda": "EV/EBITDA"})
    cols = ["company_id", "company_name", "sector", "P/E", "P/B", "EV/EBITDA",
            "FCF_yield_pct", "5yr_median_PE", "PE_vs_sector_median_pct", "flag"]
    df[cols].to_excel("output/valuation_summary.xlsx", index=False)
    df[df["flag"].isin(["Caution", "Discount"])][cols].to_csv(
        "output/valuation_flags.csv", index=False)
    print(len(df), "rows")
    print(df["flag"].value_counts())
    print("missing FCF yield:", int(df["FCF_yield_pct"].isna().sum()))


if __name__ == "__main__":
    run()
