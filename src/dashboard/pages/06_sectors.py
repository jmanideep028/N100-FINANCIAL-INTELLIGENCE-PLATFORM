import pandas as pd
import plotly.express as px
import streamlit as st

from utils.db import get_ratios, get_sectors, query

st.title("Sector Analysis")
sectors = get_sectors()
sector = st.selectbox("Sector", sorted(sectors["broad_sector"].unique()))
year = st.sidebar.selectbox("Year", list(range(2024, 2018, -1)))

r = get_ratios(year=year).dropna(subset=["net_profit_margin_pct"])
r = r.drop_duplicates("company_id", keep="last")
sales = query("SELECT company_id, sales FROM profitandloss WHERE substr(year,1,4)=?",
              (str(year),)).drop_duplicates("company_id", keep="last")
mcap = query("SELECT company_id, market_cap_crore FROM market_cap WHERE year=?", (year,))
df = (sectors.query("broad_sector == @sector")[["company_id", "sub_sector"]]
      .merge(r, on="company_id").merge(sales, on="company_id")
      .merge(mcap, on="company_id"))
cols = {"Return on equity %": "return_on_equity_pct",
        "Net margin %": "net_profit_margin_pct", "D/E": "debt_to_equity"}
for c in [*cols.values(), "sales", "market_cap_crore"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
plot = df.dropna(subset=["sales", "return_on_equity_pct", "market_cap_crore"])
if plot.empty:
    st.info("No data for this sector and year.")
    st.stop()

st.plotly_chart(px.scatter(plot, x="sales", y="return_on_equity_pct",
                           size="market_cap_crore", color="sub_sector",
                           hover_name="company_id", size_max=60,
                           labels={"sales": "Revenue (Cr)",
                                   "return_on_equity_pct": "ROE %"}))
st.caption("Bubble size is market cap (SIMULATED).")
med = pd.DataFrame({"KPI": list(cols), "Median": [df[c].median() for c in cols.values()]})
st.plotly_chart(px.bar(med, x="KPI", y="Median", title="Sector median KPIs"))
