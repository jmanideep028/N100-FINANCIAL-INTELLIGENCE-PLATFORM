"""Normaliser and quality-score sanity tests."""
import pytest

from src.analytics.quality_score import de_score, icr_score
from src.etl.normaliser import normalize_ticker, normalize_year


@pytest.mark.parametrize("raw,exp", [("Mar 2023", "2023-03"), ("Mar-23", "2023-03"), ("FY24", "2024-03"),
                                      ("Dec 2022", "2022-12"), (2023, "2023-03"), ("TTM", "PARSE_ERROR"),
                                      ("Mar 2016 9m", "2016-03"), ("2024.5", "PARSE_ERROR")])
def test_year(raw, exp):
    assert normalize_year(raw) == exp


def test_ticker_alias_and_case():
    assert normalize_ticker(" tcs ") == "TCS"
    assert normalize_ticker("AGTL") == "AGTL"  # typo is fixed by the loader and logged in data_corrections.csv


def test_score_tables():
    assert de_score(0) == 100 and de_score(1) == 70 and de_score(9) == 0
    assert icr_score(None, "Debt Free") == 100 and icr_score(5, None) == 75
