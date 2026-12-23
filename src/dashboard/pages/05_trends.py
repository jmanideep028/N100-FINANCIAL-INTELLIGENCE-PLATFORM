import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.db import get_companies, get_pl, get_ratios

METRICS = {"Revenue": "sales", "Net Profit": "net_profit",
           "ROE %": "return_on_equity_pct", "ROCE %": "return_on_capital_employed_pct",
           "Net Margin %": "net_profit_margin_pct", "D/E": "debt_to_equity",
           "FCF": "free_cash_flow_cr"}

st.title("Trend Analysis")
t = st.selectbox("Company", get_companies()["id"])
picked = st.multiselect("Metrics (up to 3)", list(METRICS), ["Revenue"], max_selections=3)
df = get_ratios(t).dropna(subset=["net_profit_margin_pct"])
df = df.merge(get_pl(t)[["year", "sales", "net_profit"]], on="year", how="left").tail(10)
if df.empty or not picked:
    st.info("No data to show.")
    st.stop()

fig = go.Figure()
for i, name in enumerate(picked):
    y = pd.to_numeric(df[METRICS[name]], errors="coerce")
    prev = y.shift()
    change = (y - prev) / prev.abs().where(prev != 0) * 100
    fig.add_trace(go.Scatter(
        x=df["year"], y=y, name=name, mode="lines+markers+text",
        text=["" if pd.isna(c) else f"{c:+.0f}%" for c in change],
        textposition="top center", yaxis="y" if i == 0 else f"y{i + 1}"))
side = {"overlaying": "y", "side": "right", "showgrid": False}
fig.update_layout(xaxis={"type": "category", "domain": [0, 0.9]},
                  yaxis2=side, yaxis3={**side, "anchor": "free", "position": 1})
st.plotly_chart(fig)
st.caption(f"{len(df)} years of data. Labels show change from the previous year.")
