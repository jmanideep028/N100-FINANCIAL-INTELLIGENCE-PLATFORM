import sqlite3

import pandas as pd
import streamlit as st

DB = "data/nifty100.db"


@st.cache_data(ttl=600)
def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Run a safe query and return a table."""
    with sqlite3.connect(DB) as conn:
        return pd.read_sql(sql, conn, params=params)


def get_companies() -> pd.DataFrame:
    """Return all companies."""
    return query("SELECT * FROM companies")


def get_sectors() -> pd.DataFrame:
    """Return all sector mappings."""
    return query("SELECT * FROM sectors")


def get_ratios(ticker: str | None = None, year: int | None = None) -> pd.DataFrame:
    """Return ratios, optionally for one ticker or year."""
    sql, p = "SELECT * FROM financial_ratios WHERE 1=1", []
    if ticker:
        sql += " AND company_id = ?"
        p.append(ticker)
    if year:
        sql += " AND substr(year,1,4) = ?"
        p.append(str(year))
    return query(sql + " ORDER BY year", tuple(p))


def get_pl(ticker: str) -> pd.DataFrame:
    """Return profit and loss history."""
    return query("SELECT * FROM profitandloss WHERE company_id=? ORDER BY year", (ticker,))


def get_bs(ticker: str) -> pd.DataFrame:
    """Return balance sheet history."""
    return query("SELECT * FROM balancesheet WHERE company_id=? ORDER BY year", (ticker,))


def get_cf(ticker: str) -> pd.DataFrame:
    """Return cash flow history."""
    return query("SELECT * FROM cashflow WHERE company_id=? ORDER BY year", (ticker,))


def get_peers(group: str) -> pd.DataFrame:
    """Return members of a peer group."""
    return query("SELECT * FROM peer_groups WHERE peer_group_name=?", (group,))


def get_valuation(ticker: str) -> pd.DataFrame:
    """Return simulated valuation history."""
    m = pd.read_excel("data/supporting/market_cap.xlsx")
    m["company_id"] = m["company_id"].str.strip().str.upper()
    return m[m["company_id"] == ticker].sort_values("year")
