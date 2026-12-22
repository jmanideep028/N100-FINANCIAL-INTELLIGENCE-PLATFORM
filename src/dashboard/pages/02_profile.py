import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from utils.db import get_companies, get_pl, get_ratios, get_sectors, query

st.title("Company Profile")
co = get_companies()
names = dict(zip(co["id"], co["company_name"]))
ticker = st.selectbox("Company name or ticker", list(names), index=None,
                      format_func=lambda t: f"{t} - {names.get(t, t)}",
                      accept_new_options=True)
if not ticker:
    st.stop()
ticker = ticker.strip().upper()
if ticker not in names:
    st.warning("Ticker not found — please try another")
    st.stop()

info = co[co["id"] == ticker].iloc[0]
sec = get_sectors().query("company_id == @ticker")
st.header(info["company_name"])
if not sec.empty:
    s = sec.iloc[0]
    st.caption(f"{ticker} | {s['broad_sector']} | {s['sub_sector']}")
st.write(info["about_company"] or "No description available.")

r = get_ratios(ticker).dropna(subset=["net_profit_margin_pct"]).tail(10)
if r.empty:
    st.info("No ratio data available.")
    st.stop()
last = r.iloc[-1]
tiles = [("ROE %", "return_on_equity_pct"), ("ROCE %", "return_on_capital_employed_pct"),
         ("Net Profit Margin %", "net_profit_margin_pct"), ("D/E", "debt_to_equity"),
         ("Revenue CAGR 5yr %", "revenue_cagr_5yr"), ("FCF (Cr)", "free_cash_flow_cr")]
boxes = st.columns(3) + st.columns(3)
for box, (label, col) in zip(boxes, tiles):
    v = pd.to_numeric(last[col], errors="coerce")
    box.metric(label, "N/A" if pd.isna(v) else f"{v:,.2f}")

pl = get_pl(ticker).tail(10)
st.caption(f"Showing {len(pl)} years of data")
fig = go.Figure([go.Bar(x=pl["year"], y=pl["sales"], name="Revenue"),
                 go.Bar(x=pl["year"], y=pl["net_profit"], name="Net Profit")])
fig.update_layout(title="Revenue and Net Profit (Cr)", xaxis_type="category")
st.plotly_chart(fig)

fig = make_subplots(specs=[[{"secondary_y": True}]])
fig.add_trace(go.Scatter(x=r["year"], y=r["return_on_equity_pct"], name="ROE %"))
fig.add_trace(go.Scatter(x=r["year"], y=r["return_on_capital_employed_pct"],
                         name="ROCE %"), secondary_y=True)
fig.update_layout(title="ROE and ROCE", xaxis_type="category")
st.plotly_chart(fig)

pc = query("SELECT pros, cons FROM prosandcons WHERE company_id=?", (ticker,))
st.subheader("Pros and cons")
pros, cons = pc["pros"].dropna(), pc["cons"].dropna()
for text in pros:
    st.markdown(f"✅ {text}")
for text in cons:
    st.markdown(f"❌ {text}")
if pros.empty and cons.empty:
    st.write("Not available yet.")
