"""Cash-flow KPIs and the capital-allocation classifier (Sprint 2, Day 11)."""
from __future__ import annotations

import math


def _n(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


def free_cash_flow(cfo, cfi):
    """FCF = operating + investing activity; negative allowed."""
    a, b = _n(cfo), _n(cfi)
    return None if a is None or b is None else a + b


def cfo_pat_ratio(cfo, pat):
    """CFO / PAT; None if PAT is 0 or missing."""
    a, p = _n(cfo), _n(pat)
    return None if a is None or not p else a / p


def cfo_quality_label(avg_ratio):
    """High Quality >1.0, Moderate 0.5-1.0, Accrual Risk <0.5."""
    v = _n(avg_ratio)
    if v is None:
        return None
    return "High Quality" if v > 1.0 else ("Moderate" if v >= 0.5 else "Accrual Risk")


def capex_intensity(cfi, sales):
    """abs(investing) / sales x 100; None if sales is 0."""
    c, s = _n(cfi), _n(sales)
    return None if c is None or not s else abs(c) / s * 100


def capex_label(intensity):
    """Asset Light <3%, Moderate 3-8%, Capital Intensive >8%."""
    v = _n(intensity)
    if v is None:
        return None
    return "Asset Light" if v < 3 else ("Moderate" if v <= 8 else "Capital Intensive")


def fcf_conversion(fcf, operating_profit):
    """FCF / operating profit x 100; None if operating profit is 0."""
    f, o = _n(fcf), _n(operating_profit)
    return None if f is None or not o else f / o * 100


def sign(x):
    """'+' for positive values, '-' otherwise (zero counts as '-')."""
    v = _n(x)
    return None if v is None else ("+" if v > 0 else "-")


HIGH_CFO_PAT = 1.0  # threshold splitting Reinvestor / Shareholder Returns (decision D4)
PATTERNS = {
    ("+", "+", "-"): "Liquidating Assets",
    ("-", "+", "+"): "Distress Signal",
    ("-", "-", "+"): "Growth Funded by Debt",
    ("+", "+", "+"): "Cash Accumulator",
    ("-", "-", "-"): "Pre-Revenue",
    ("+", "-", "+"): "Mixed",
    ("-", "+", "-"): "Unclassified (-,+,-)",  # not defined in the spec
}


def allocation_pattern(cfo, cfi, cff, cfo_pat=None):
    """Classify (CFO, CFI, CFF) signs into one of 8 capital-allocation patterns."""
    key = (sign(cfo), sign(cfi), sign(cff))
    if None in key:
        return None
    if key == ("+", "-", "-"):
        r = _n(cfo_pat)
        return "Shareholder Returns" if r is not None and r > HIGH_CFO_PAT else "Reinvestor"
    return PATTERNS[key]
