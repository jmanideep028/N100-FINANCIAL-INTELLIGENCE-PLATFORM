import pandas as pd
import plotly.express as px
import streamlit as st

from utils.db import get_ratios, get_sectors, query


def fmt(value: float, suffix: str = "") -> str:
    """Format a number, or show N/A."""
    return "N/A" if pd.isna(value) else f"{value:,.2f}{suffix}"


st.title("Home")
year = st.sidebar.selectbox("Year", list(range(2024, 2018, -1)))

df = get_ratios(year=year).dropna(subset=["net_profit_margin_pct"]).drop_duplicates("company_id", keep="last")
if df.empty:
    st.warning("No data for this year.")
    st.stop()

cols = ["return_on_equity_pct", "debt_to_equity", "revenue_cagr_5yr",
        "composite_quality_score"]
df[cols] = df[cols].apply(pd.to_numeric, errors="coerce")
mc = query("SELECT pe_ratio FROM market_cap WHERE year = ?", (year,))

a, b, c = st.columns(3)
a.metric("Average ROE", fmt(df["return_on_equity_pct"].mean(), "%"))
b.metric("Median P/E (SIMULATED)", fmt(mc["pe_ratio"].median()))
c.metric("Median D/E", fmt(df["debt_to_equity"].median()))
d, e, f = st.columns(3)
d.metric("Total Companies", len(df))
e.metric("Median Revenue CAGR 5yr", fmt(df["revenue_cagr_5yr"].median(), "%"))
f.metric("Debt-Free Companies", int((df["debt_to_equity"] == 0).sum()))

st.subheader("Companies by sector")
counts = get_sectors()["broad_sector"].value_counts().reset_index()
st.plotly_chart(px.pie(counts, names="broad_sector", values="count", hole=0.5))

st.subheader("Top 5 by composite quality score")
top = df.dropna(subset=["composite_quality_score"]).nlargest(5, "composite_quality_score")
st.dataframe(top[["company_id", "company_name", "broad_sector",
                  "composite_quality_score"]], hide_index=True)
