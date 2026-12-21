"""Day 10 unit tests: all six CAGR edge cases."""
import pytest

from src.analytics.cagr import compute_cagr, window_cagr


def test_spec_example_100_to_161_over_5y():
    v, f = compute_cagr(100, 161, 5)
    assert v == pytest.approx(10.0, abs=0.05) and f is None


def test_normal_cagr_doubling():
    v, _ = compute_cagr(100, 200, 1)
    assert v == pytest.approx(100.0)


def test_turnaround():
    assert compute_cagr(-100, 200, 5) == (None, "TURNAROUND")


def test_decline_to_loss():
    assert compute_cagr(100, -50, 5) == (None, "DECLINE_TO_LOSS")


def test_both_negative():
    assert compute_cagr(-100, -50, 3) == (None, "BOTH_NEGATIVE")


def test_zero_base():
    assert compute_cagr(0, 100, 3) == (None, "ZERO_BASE")


def test_insufficient_history_flag():
    assert compute_cagr(100, 200, 5, has_history=False) == (None, "INSUFFICIENT")


def test_missing_value_is_insufficient():
    assert compute_cagr(float("nan"), 200, 5) == (None, "INSUFFICIENT")


def test_window_uses_fiscal_year_lookup():
    v, f = window_cagr({2019: 100, 2024: 161}, 2024, 5)
    assert f is None and v == pytest.approx(10.0, abs=0.05)


def test_window_missing_start_year_insufficient():
    assert window_cagr({2021: 100, 2024: 161}, 2024, 5) == (None, "INSUFFICIENT")
