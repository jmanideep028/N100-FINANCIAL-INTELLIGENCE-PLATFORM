"""Day 8-9 unit tests: profitability, leverage, efficiency."""
import pytest

from src.analytics import ratios as R


def test_npm_normal():
    assert R.net_profit_margin(20, 200) == pytest.approx(10.0)


def test_npm_zero_sales_none():
    assert R.net_profit_margin(20, 0) is None


def test_opm_normal():
    assert R.operating_profit_margin(30, 200) == pytest.approx(15.0)


def test_opm_mismatch_flag_true():
    assert R.opm_mismatch(15.0, 12.0) is True


def test_opm_mismatch_flag_false_within_1pt():
    assert R.opm_mismatch(15.0, 14.5) is False


def test_roe_positive_equity():
    assert R.roe(100, 100, 400) == pytest.approx(20.0)


def test_roe_negative_equity_none():
    assert R.roe(100, 50, -100) is None


def test_roce_and_ebit():
    e = R.ebit(100, 20)
    assert e == 80
    assert R.roce(e, 100, 300, 100) == pytest.approx(16.0)


def test_roa_zero_assets_none():
    assert R.roa(10, 0) is None
    assert R.roa(10, 200) == pytest.approx(5.0)


def test_de_debt_free_returns_zero_not_none():
    assert R.debt_to_equity(0, 100, 400) == 0


def test_de_normal():
    assert R.debt_to_equity(250, 100, 400) == pytest.approx(0.5)


def test_high_leverage_flag_non_financial():
    assert R.high_leverage_flag(6, False) is True


def test_high_leverage_flag_suppressed_for_financials():
    assert R.high_leverage_flag(12, True) is False


def test_icr_interest_zero_none_and_label():
    assert R.interest_coverage(100, 10, 0) is None
    assert R.icr_label(0) == "Debt Free"
    assert R.icr_label(5) is None


def test_icr_normal_and_warning():
    v = R.interest_coverage(100, 20, 100)
    assert v == pytest.approx(1.2)
    assert R.icr_warning(v) is True
    assert R.icr_warning(3.0) is False


def test_net_debt_and_asset_turnover():
    assert R.net_debt(500, 120) == 380
    assert R.asset_turnover(300, 0) is None
    assert R.asset_turnover(300, 150) == pytest.approx(2.0)


def test_book_value_per_share():
    assert R.book_value_per_share(10, 90, 10) == pytest.approx(100.0)
