import sys, os; sys.path.insert(0, os.getcwd())
import numpy as np, pandas as pd, openpyxl, pytest
from src.analytics.features import build, cagr, norm_year
from src.analytics.peer import load_peers, peer_percentiles, peer_lookup, percent_rank
from src.screener.engine import composite, load_config, run_preset, apply_filters

@pytest.fixture(scope="module")
def D():
    f, _, _ = build(); return composite(f)
@pytest.fixture(scope="module")
def PP(D): return peer_percentiles(D, load_peers())

def test_universe(D): assert len(D) == 92
@pytest.mark.parametrize("name", list(load_config()))
def test_preset_5_to_50(D, name): assert 5 <= len(run_preset(D, name, load_config())) <= 50
def test_quality_rules(D):
    r = run_preset(D, "Quality Compounder", load_config())
    assert (r.roe > 15).all() and (r[r.broad_sector != "Financials"].de < 1).all() and (r.fcf > 0).all()
def test_score_range(D): assert D.composite_score.dropna().between(0, 100).all()
def test_sorted(D):
    r = run_preset(D, "Dividend Champion", load_config()); assert r.composite_score.is_monotonic_decreasing
def test_financials_skip_de(D):
    out = apply_filters(D, [dict(metric="de", op="lt", value=1.0)]); assert "Financials" in set(out.broad_sector)
def test_icr_debt_free(D):
    assert len(apply_filters(D, [dict(metric="icr", op="gt", value=1e6)])) >= (D.icr_label == "Debt Free").sum()
def test_it_roe_top_has_top_pctile(D, PP):
    g = PP[(PP.peer_group_name == "IT Services") & (PP.metric == "roe")].dropna(subset=["value"])
    assert g.loc[g.value.idxmax()].percentile_rank == g.percentile_rank.max() == 1.0
def test_fmcg_roe(D, PP):
    g = PP[(PP.peer_group_name == "FMCG") & (PP.metric == "roe")].dropna(subset=["value"])
    assert g.loc[g.value.idxmax()].percentile_rank == 1.0
def test_de_inverted(PP):
    g = PP[(PP.peer_group_name == "Private Banks") & (PP.metric == "de")].dropna(subset=["value"])
    assert g.loc[g.value.idxmin()].percentile_rank == 1.0
def test_11_groups(PP): assert PP.peer_group_name.nunique() == 11
def test_no_peer_message(): assert peer_lookup("ZZZ", load_peers()) == "No peer group assigned"
def test_percent_rank(): assert percent_rank(pd.Series([1, 2, 3])).tolist() == [0, .5, 1]
@pytest.mark.parametrize("s,e,exp", [({2019: 100, 2024: 161}, 2024, "OK"), ({2019: -100, 2024: 200}, 2024, "TURNAROUND"),
    ({2019: 100, 2024: -5}, 2024, "DECLINE_TO_LOSS"), ({2019: -1, 2024: -5}, 2024, "BOTH_NEGATIVE"),
    ({2019: 0, 2024: 5}, 2024, "ZERO_BASE"), ({2024: 5}, 2024, "INSUFFICIENT")])
def test_cagr_flags(s, e, exp): assert cagr(s, e, 5)[1] == exp
def test_cagr_value(): assert abs(cagr({2019: 100, 2024: 161}, 2024, 5)[0] - 10.0) < 0.1
@pytest.mark.parametrize("raw,exp", [("Mar 2023", "2023-03"), ("Mar-23", "2023-03"), ("2023", "2023-03"), ("Dec 2022", "2022-12"), ("TTM", None)])
def test_year(raw, exp): assert norm_year(raw) == exp
def test_excel_sheets():
    assert len(openpyxl.load_workbook("output/screener_output.xlsx").sheetnames) == 6
    assert len(openpyxl.load_workbook("output/peer_comparison.xlsx").sheetnames) == 11
def test_radar_count():
    assert len([f for f in os.listdir("reports/radar_charts") if f.endswith(".png")]) == 92
