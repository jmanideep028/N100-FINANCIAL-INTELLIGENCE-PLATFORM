import plotly.graph_objects as go
import streamlit as st

from utils.db import query

BENCHMARKS = {"HDFCBANK", "SBIN", "TCS", "SUNPHARMA", "MARUTI", "LICI",
              "RELIANCE", "NTPC", "TATASTEEL", "HINDUNILVR", "BAJFINANCE"}

st.title("Peer Comparison")
pp = query("SELECT * FROM peer_percentiles")
group = st.selectbox("Peer group", sorted(pp["peer_group_name"].unique()))
data = pp[pp["peer_group_name"] == group]
company = st.selectbox("Company", sorted(data["company_id"].unique()))

order = list(data["metric"].unique())
axes = [m for m in order
        if not any(w in m.lower() for w in ("icr", "coverage", "turnover"))][:8]
ranks = data.pivot_table(index="company_id", columns="metric",
                         values="percentile_rank", dropna=False) * 100
ranks = ranks.reindex(columns=axes)

fig = go.Figure()
for name, row, fill in [(company, ranks.loc[company], "toself"),
                        ("Group average", ranks.mean(), "none")]:
    values = row.fillna(0).tolist()
    fig.add_trace(go.Scatterpolar(r=values + values[:1], theta=axes + axes[:1],
                                  name=name, fill=fill))
fig.update_layout(polar={"radialaxis": {"range": [0, 100]}})
st.plotly_chart(fig)
st.caption("Percentile within the group. Higher is better, including D/E. "
           "Missing values are drawn as 0.")

table = data.pivot_table(index="company_id", columns="metric",
                         values="value", dropna=False).reindex(columns=order)
st.dataframe(table.style.apply(
    lambda r: ["background-color: #7a5c00" if r.name in BENCHMARKS else ""] * len(r),
    axis=1).format("{:.2f}", na_rep="N/A"), placeholder="N/A")
