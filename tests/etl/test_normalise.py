"""Unit tests for normalize_year (23) and normalize_ticker (17)."""

import pytest

from src.etl.normaliser import PARSE_ERROR, normalize_ticker, normalize_year


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Mar-23", "2023-03"),
        ("Mar 23", "2023-03"),
        ("Mar 2023", "2023-03"),
        ("March-2023", "2023-03"),
        ("March 2023", "2023-03"),
        ("mar 2023", "2023-03"),
        (2023, "2023-03"),
        ("2023", "2023-03"),
        (2023.0, "2023-03"),
        ("FY23", "2023-03"),
        ("FY2023", "2023-03"),
        ("fy24", "2024-03"),
        ("Dec-22", "2022-12"),
        ("Dec 2012", "2012-12"),
        ("Jun-23", "2023-06"),
        ("Sep 2011", "2011-09"),
        ("2023-03", "2023-03"),
        ("2022-12", "2022-12"),
        ("  Mar 2023  ", "2023-03"),
        ("Mar 2016 9m", "2016-03"),
        ("Mar 2023 15", "2023-03"),
        ("Mar-99", "1999-03"),
        ("Mar 2011", "2011-03"),
    ],
)
def test_year_valid(raw, expected):
    assert normalize_year(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "garbage",
        "xyz",
        "TTM",
        "",
        "   ",
        None,
        float("nan"),
        "2024.5",
        2024.5,
        "2023-13",
        "Foo-23",
        "Mar",
        "13",
        True,
    ],
)
def test_year_invalid(raw):
    assert normalize_year(raw) == PARSE_ERROR


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("TCS", "TCS"),
        ("tcs", "TCS"),
        (" tcs ", "TCS"),
        ("\tINFY\n", "INFY"),
        ("\xa0TCS", "TCS"),
        ("BAJAJ-AUTO", "BAJAJ-AUTO"),
        ("bajaj-auto", "BAJAJ-AUTO"),
        ("M&M", "M&M"),
        ("m&m", "M&M"),
        ("L&TFH", "L&TFH"),
    ],
)
def test_ticker_valid(raw, expected):
    assert normalize_ticker(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [None, float("nan"), "", "   ", "A", "X" * 13, "TC S", "TCS!", "NSE:TCS"],
)
def test_ticker_invalid(raw):
    assert normalize_ticker(raw) is None
