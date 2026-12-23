import sqlite3

import openpyxl
import pandas as pd

c = sqlite3.connect("file:data/nifty100.db?mode=ro", uri=True)
ids = set(pd.read_sql("select id from companies", c)["id"])


def raw(name):
    d = pd.read_excel(f"data/raw/{name}.xlsx", header=1)
    d["company_id"] = d["company_id"].astype(str).str.strip().str.upper()
    date = pd.to_datetime(d["year"].astype(str).str.strip(), format="%b %Y", errors="coerce")
    d["label"], d["year"] = d["year"], date.dt.strftime("%Y-%m")
    return d


print("== 1. Rejected rows")
tables = {n: raw(n) for n in ["profitandloss", "balancesheet", "cashflow"]}
for n, d in tables.items():
    print(n, "unread year labels:", d[d.year.isna()].label.value_counts().to_dict())
    print(n, "unknown tickers:", sorted(set(d.company_id) - ids))

print("== 2. Five company review (raw vs database)")
fields = {"profitandloss": ["sales", "net_profit"], "balancesheet": ["borrowings", "reserves"],
          "cashflow": ["operating_activity"]}
for t in ["TCS", "INFY", "RELIANCE", "SUNPHARMA", "TATASTEEL"]:
    for n, cols in fields.items():
        a = tables[n].dropna(subset=["year"]).query("company_id == @t")
        a = a.drop_duplicates("year", keep="last").set_index("year")[cols]
        b = pd.read_sql(f"select * from {n} where company_id=?", c, params=(t,))
        b = b.set_index("year")[cols]
        x, y = a.align(b)
        bad = ((x - y).abs() > 0.01) | (x.isna() != y.isna())
        print(t, n, "years:", len(b), "mismatched rows:", int(bad.any(axis=1).sum()))

print("== 3. ROE and 5yr revenue CAGR recomputed from raw")
pl = tables["profitandloss"].drop_duplicates(["company_id", "year"], keep="last")
bs = tables["balancesheet"].drop_duplicates(["company_id", "year"], keep="last")
for t in ["TCS", "INFY", "HINDUNILVR"]:
    p = pl[pl.company_id == t].set_index("year")
    b = bs[bs.company_id == t].set_index("year").loc["2024-03"]
    roe = p.loc["2024-03", "net_profit"] / (b.equity_capital + b.reserves) * 100
    cagr = ((p.loc["2024-03", "sales"] / p.loc["2019-03", "sales"]) ** 0.2 - 1) * 100
    db = c.execute("select return_on_equity_pct, revenue_cagr_5yr from financial_ratios "
                   "where company_id=? and year='2024-03'", (t,)).fetchone()
    print(t, f"ROE raw {roe:.2f} db {db[0]:.2f} | CAGR raw {cagr:.2f} db {db[1]:.2f}")

print("== 4. Screener Excel")
for s in openpyxl.load_workbook("output/screener_output.xlsx"):
    fills = [str(x.fill.fgColor.rgb)[-6:] for r in s.iter_rows() for x in r if x.fill.fill_type]
    print(s.title, "green", fills.count("C6EFCE"), "red", fills.count("FFC7CE"),
          "| adjusted:", "ADJUSTED" in str(s["A1"].value))

print("== 5. Sectors and ABB")
src = pd.read_excel("data/supporting/sectors.xlsx")
print("sectors in source file:", src["broad_sector"].nunique())
print(c.execute("select company_name, about_company from companies where id='ABB'").fetchone())
