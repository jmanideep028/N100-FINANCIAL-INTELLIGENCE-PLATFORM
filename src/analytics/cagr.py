"""CAGR engine with the six edge-case handlers (Sprint 2, Day 10)."""
from __future__ import annotations

import math

FLAGS = ("INSUFFICIENT", "ZERO_BASE", "DECLINE_TO_LOSS", "TURNAROUND", "BOTH_NEGATIVE")


def _n(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


def compute_cagr(start, end, n, has_history=True):
    """Return (cagr_pct, flag). Flag is None when CAGR is computed normally."""
    s, e = _n(start), _n(end)
    if not has_history or s is None or e is None:
        return None, "INSUFFICIENT"
    if s == 0:
        return None, "ZERO_BASE"
    if s > 0 and e > 0:
        return ((e / s) ** (1.0 / n) - 1) * 100, None
    if s > 0:
        return None, "DECLINE_TO_LOSS"
    if e > 0:
        return None, "TURNAROUND"
    return None, "BOTH_NEGATIVE"


def window_cagr(values_by_year, end_year, n):
    """CAGR over n years using a {fiscal_year: value} dict; INSUFFICIENT if start year absent."""
    start_year = end_year - n
    if end_year not in values_by_year or start_year not in values_by_year:
        return None, "INSUFFICIENT"
    return compute_cagr(values_by_year[start_year], values_by_year[end_year], n)
