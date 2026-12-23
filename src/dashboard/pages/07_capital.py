import pandas as pd
import plotly.express as px
import streamlit as st

st.title("Capital Allocation Map")
d = pd.read_csv("output/capital_allocation.csv")
d["y"] = d["year"].astype(str).str[:4]
year = st.sidebar.selectbox("Year", sorted(d["y"].unique(), reverse=True))
d = d[d["y"] == year].drop_duplicates("company_id", keep="last")
st.plotly_chart(px.treemap(d, path=["pattern_label", "company_id"]))
st.caption(f"{len(d)} companies. Click a pattern to zoom in.")
pattern = st.selectbox("Pattern", sorted(d["pattern_label"].unique()))
st.dataframe(d[d["pattern_label"] == pattern][["company_id", "year"]], hide_index=True)
st.download_button("Download CSV", d.drop(columns="y").to_csv(index=False),
                   "capital_allocation.csv", "text/csv")
