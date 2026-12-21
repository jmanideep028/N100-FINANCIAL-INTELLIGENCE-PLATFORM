"""Profitability, leverage and efficiency ratios (Sprint 2, Days 8-9)."""
from __future__ import annotations

import math


def _n(x):
    """Return a float, or None for None/NaN."""
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


def net_profit_margin(net_profit, sales):
    """Net profit / sales x 100; None if sales is 0 or missing."""
    np_, s = _n(net_profit), _n(sales)
    if np_ is None or not s:
        return None
    return np_ / s * 100


def operating_profit_margin(operating_profit, sales):
    """Operating profit / sales x 100; None if sales is 0 or missing."""
    op, s = _n(operating_profit), _n(sales)
    if op is None or not s:
        return None
    return op / s * 100


def opm_mismatch(computed, source, tol=1.0):
    """True when computed and source OPM differ by more than tol points."""
    c, s = _n(computed), _n(source)
    return c is not None and s is not None and abs(c - s) > tol


def ebit(operating_profit, depreciation):
    """EBIT = operating profit - depreciation."""
    op, d = _n(operating_profit), _n(depreciation)
    if op is None:
        return None
    return op - (d or 0.0)


def roe(net_profit, equity_capital, reserves):
    """Net profit / (equity + reserves) x 100; None if base <= 0."""
    np_, e, r = _n(net_profit), _n(equity_capital), _n(reserves)
    if np_ is None or e is None:
        return None
    base = e + (r or 0.0)
    return None if base <= 0 else np_ / base * 100


def roce(ebit_value, equity_capital, reserves, borrowings):
    """EBIT / (equity + reserves + borrowings) x 100; None if base <= 0."""
    eb, e = _n(ebit_value), _n(equity_capital)
    if eb is None or e is None:
        return None
    base = e + (_n(reserves) or 0.0) + (_n(borrowings) or 0.0)
    return None if base <= 0 else eb / base * 100


def roa(net_profit, total_assets):
    """Net profit / total assets x 100; None if assets is 0."""
    np_, ta = _n(net_profit), _n(total_assets)
    if np_ is None or not ta:
        return None
    return np_ / ta * 100


def debt_to_equity(borrowings, equity_capital, reserves):
    """Borrowings / (equity + reserves); 0 (not None) when debt-free."""
    b = _n(borrowings)
    if b is None:
        return None
    if b == 0:
        return 0.0
    e = _n(equity_capital)
    if e is None:
        return None
    base = e + (_n(reserves) or 0.0)
    return None if base <= 0 else b / base


def high_leverage_flag(de, is_financial):
    """True if D/E > 5 and the company is not in Financials."""
    d = _n(de)
    return bool(d is not None and d > 5 and not is_financial)


def interest_coverage(operating_profit, other_income, interest):
    """(operating profit + other income) / interest; None if interest is 0."""
    op, oi, i = _n(operating_profit), _n(other_income), _n(interest)
    if op is None or not i:
        return None
    return (op + (oi or 0.0)) / i


def icr_label(interest):
    """'Debt Free' when interest is exactly 0, otherwise None."""
    i = _n(interest)
    return "Debt Free" if i is not None and i == 0 else None


def icr_warning(icr):
    """True if interest coverage is below 1.5x."""
    v = _n(icr)
    return bool(v is not None and v < 1.5)


def net_debt(borrowings, investments):
    """Borrowings - investments (investments as liquid-asset proxy)."""
    b = _n(borrowings)
    if b is None:
        return None
    return b - (_n(investments) or 0.0)


def net_debt_to_ebitda(net_debt_value, operating_profit):
    """Net debt / EBITDA; None if EBITDA <= 0."""
    nd, op = _n(net_debt_value), _n(operating_profit)
    if nd is None or op is None or op <= 0:
        return None
    return nd / op


def asset_turnover(sales, total_assets):
    """Sales / total assets; None if assets is 0."""
    s, ta = _n(sales), _n(total_assets)
    if s is None or not ta:
        return None
    return s / ta


def fixed_asset_turnover(sales, fixed_assets):
    """Sales / fixed assets; None if fixed assets is 0."""
    s, fa = _n(sales), _n(fixed_assets)
    if s is None or not fa:
        return None
    return s / fa


def working_capital_days(other_asset, other_liabilities, sales):
    """(other assets - other liabilities) / sales x 365."""
    a, l, s = _n(other_asset), _n(other_liabilities), _n(sales)
    if a is None or l is None or not s:
        return None
    return (a - l) / s * 365


def book_value_per_share(equity_capital, reserves, face_value):
    """(equity + reserves) / (equity capital / face value)."""
    e, r, fv = _n(equity_capital), _n(reserves), _n(face_value)
    if e is None or not fv or e == 0:
        return None
    return (e + (r or 0.0)) / (e / fv)
