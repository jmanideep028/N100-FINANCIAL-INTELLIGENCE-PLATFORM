"""Day 11 unit tests: cash-flow KPIs and capital allocation."""
import pytest

from src.analytics import cashflow_kpis as K


def test_fcf_negative_allowed():
    assert K.free_cash_flow(100, -150) == -50


def test_cfo_quality_labels():
    assert K.cfo_quality_label(1.2) == "High Quality"
    assert K.cfo_quality_label(0.7) == "Moderate"
    assert K.cfo_quality_label(0.3) == "Accrual Risk"


def test_cfo_pat_zero_pat_none():
    assert K.cfo_pat_ratio(100, 0) is None


def test_capex_intensity_labels():
    assert K.capex_label(K.capex_intensity(-20, 1000)) == "Asset Light"
    assert K.capex_label(K.capex_intensity(-50, 1000)) == "Moderate"
    assert K.capex_label(K.capex_intensity(-120, 1000)) == "Capital Intensive"


def test_fcf_conversion_zero_op_none():
    assert K.fcf_conversion(50, 0) is None
    assert K.fcf_conversion(50, 100) == pytest.approx(50.0)


@pytest.mark.parametrize("signs,expected", [
    ((1, -1, -1, 0.5), "Reinvestor"),
    ((1, -1, -1, 1.5), "Shareholder Returns"),
    ((1, 1, -1, None), "Liquidating Assets"),
    ((-1, 1, 1, None), "Distress Signal"),
    ((-1, -1, 1, None), "Growth Funded by Debt"),
    ((1, 1, 1, None), "Cash Accumulator"),
    ((-1, -1, -1, None), "Pre-Revenue"),
    ((1, -1, 1, None), "Mixed"),
])
def test_allocation_patterns(signs, expected):
    cfo, cfi, cff, r = signs
    assert K.allocation_pattern(cfo, cfi, cff, r) == expected
