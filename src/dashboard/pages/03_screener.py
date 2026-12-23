import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from src.analytics.features import build
from src.screener.engine import composite, load_config, run_preset
from utils.db import get_companies

SLIDERS = {  # column: (label, lowest, highest, is_minimum)
    "roe": ("ROE min %", -50.0, 100.0, True),
    "de": ("D/E max", 0.0, 20.0, False),
    "fcf": ("FCF min (Cr)", -50000.0, 100000.0, True),
    "rev_cagr_5y": ("Revenue CAGR 5yr min %", -50.0, 100.0, True),
    "pat_cagr_5y": ("PAT CAGR 5yr min %", -50.0, 100.0, True),
    "opm": ("OPM min %", -50.0, 100.0, True),
    "pe": ("P/E max (SIMULATED)", 0.0, 100.0, False),
    "pb": ("P/B max (SIMULATED)", 0.0, 30.0, False),
    "div_yield": ("Dividend Yield min % (SIMULATED)", 0.0, 10.0, True),
    "icr": ("Interest Cover min", 0.0, 50.0, True),
}


@st.cache_data(ttl=600)
def load_data():
    """Return the scored company table."""
    return composite(build()[0])


def off(col):
    """Return the slider position that applies no filter."""
    _, low, high, is_min = SLIDERS[col]
    return low if is_min else high


def apply_preset(name):
    """Fill the sliders from a preset."""
    for col in SLIDERS:
        st.session_state[col] = off(col)
    for rule in cfg[name]["filters"]:
        col = rule["metric"]
        if col in SLIDERS:
            low, high = SLIDERS[col][1], SLIDERS[col][2]
            st.session_state[col] = min(max(float(rule["value"]), low), high)
    st.session_state["preset"] = name


def clear_preset():
    """Switch to custom filtering."""
    st.session_state["preset"] = None


st.title("Screener")
data, cfg = load_data(), load_config()
for col in SLIDERS:
    st.session_state.setdefault(col, off(col))

for box, name in zip(st.columns(3) + st.columns(3), cfg):
    box.button(name, on_click=apply_preset, args=(name,))
for col, (label, low, high, _) in SLIDERS.items():
    st.sidebar.slider(label, low, high, key=col, on_change=clear_preset)

preset = st.session_state.get("preset")
if preset:
    result = run_preset(data, preset, cfg)
    st.caption(f"Preset: {preset}. Move a slider to switch to custom filters.")
else:
    result = data
    for col, (_, _, _, is_min) in SLIDERS.items():
        value = st.session_state[col]
        if value == off(col):
            continue
        keep = result[col] >= value if is_min else result[col] <= value
        if col == "de":
            keep |= result["broad_sector"] == "Financials"
        if col == "icr":
            keep |= result["icr_label"] == "Debt Free"
        result = result[keep]

names = dict(zip(get_companies()["id"], get_companies()["company_name"]))
table = result.assign(name=result["company_id"].map(names))
score = [c for c in table.columns if c.startswith("composite")]
table = table[["company_id", "name", "broad_sector", *score, *SLIDERS]]
table = table.rename(columns={c: SLIDERS[c][0].replace(" min", "").replace(" max", "") for c in SLIDERS})

st.subheader(f"{len(table)} companies match your filters")
st.dataframe(table, hide_index=True, placeholder="N/A")
st.download_button("Download CSV", table.to_csv(index=False), "screener.csv", "text/csv")
