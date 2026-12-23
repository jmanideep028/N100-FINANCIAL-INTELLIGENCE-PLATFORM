import requests
import streamlit as st

from utils.db import get_companies, query


@st.cache_data(ttl=600)
def missing(url: str) -> bool:
    """Return True if the link gives a 404."""
    try:
        with requests.get(url, stream=True, timeout=5,
                          headers={"User-Agent": "Mozilla/5.0"}) as r:
            return r.status_code == 404
    except requests.RequestException:
        return False


st.title("Annual Reports")
t = st.selectbox("Company", get_companies()["id"])
d = query("SELECT * FROM documents WHERE company_id=?", (t,))
d.columns = d.columns.str.lower()
if d.empty:
    st.info("No reports available.")
    st.stop()
for row in d.sort_values("year", ascending=False).itertuples():
    url = row.annual_report
    if not isinstance(url, str) or not url.startswith("http") or missing(url):
        st.markdown(f"{row.year}: :red-badge[Report unavailable]")
    else:
        st.markdown(f"{row.year}: [Open annual report]({url})")
