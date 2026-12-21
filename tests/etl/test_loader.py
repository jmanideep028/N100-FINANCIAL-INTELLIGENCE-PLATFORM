"""Loader smoke tests against the real Excel files."""

import pytest

from src.etl.loader import CORE, SUPPORTING, load_table, read_excel

EXPECTED_ROWS = {
    "companies": 92,
    "profitandloss": 1276,
    "balancesheet": 1312,
    "cashflow": 1187,
    "analysis": 20,
    "documents": 1585,
    "prosandcons": 16,
    "sectors": 92,
    "stock_prices": 5520,
    "market_cap": 552,
    "financial_ratios": 1184,
    "peer_groups": 56,
}


@pytest.mark.parametrize("name", CORE + SUPPORTING)
def test_raw_row_counts(name):
    assert len(read_excel(name)) == EXPECTED_ROWS[name]


def test_companies_clean():
    df, rejects = load_table("companies")
    assert len(df) == 92 and rejects.empty
    assert not df["company_name"].str.contains("\n").any()


@pytest.mark.parametrize("name", ["profitandloss", "balancesheet", "cashflow"])
def test_years_are_normalised(name):
    df, _ = load_table(name)
    assert df["year"].str.match(r"^\d{4}-\d{2}$").all()


def test_unknown_dataset():
    with pytest.raises(ValueError):
        read_excel("nope")
