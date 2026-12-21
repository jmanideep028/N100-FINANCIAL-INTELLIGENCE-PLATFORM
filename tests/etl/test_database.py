"""End-to-end ETL tests: build a throw-away database and check the exit criteria."""

import sqlite3

import pandas as pd
import pytest

from src.etl.loader import LOAD_ORDER, ROOT, build_database


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    folder = tmp_path_factory.mktemp("etl")
    res = build_database(folder / "test.db", out_dir=folder)
    return res, folder


def q(folder, sql):
    with sqlite3.connect(folder / "test.db") as conn:
        return conn.execute(sql).fetchall()


def test_company_count(built):
    assert q(built[1], "SELECT COUNT(*) FROM companies")[0][0] == 92


def test_foreign_key_check_is_empty(built):
    assert built[0]["fk_violations"] == []
    assert q(built[1], "PRAGMA foreign_key_check") == []


def test_no_critical_failures_left(built):
    assert built[0]["critical_unresolved"] == 0


def test_all_twelve_tables_populated(built):
    for name in LOAD_ORDER:
        assert q(built[1], f"SELECT COUNT(*) FROM {name}")[0][0] > 0


def test_years_are_normalised_in_db(built):
    sql = (
        "SELECT COUNT(*) FROM profitandloss "
        "WHERE year NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'"
    )
    assert q(built[1], sql)[0][0] == 0


def test_no_duplicate_keys(built):
    sql = (
        "SELECT COUNT(*) FROM (SELECT 1 FROM cashflow "
        "GROUP BY company_id, year HAVING COUNT(*) > 1)"
    )
    assert q(built[1], sql)[0][0] == 0


def test_net_cash_identity_after_fix(built):
    sql = """SELECT COUNT(*) FROM cashflow WHERE ABS(net_cash_flow -
             (operating_activity + investing_activity + financing_activity)) > 10"""
    assert q(built[1], sql)[0][0] == 0


def test_audit_file_has_spec_columns(built):
    audit = pd.read_csv(built[1] / "load_audit.csv")
    assert {
        "table",
        "rows_in",
        "rows_out",
        "rejected",
        "timestamp",
        "runtime_s",
    } <= set(audit)
    assert (audit["rows_in"] - audit["rows_out"] == audit["rejected"]).all()
    assert audit["critical_unresolved"].sum() == 0


def test_failures_file_has_required_columns(built):
    fails = pd.read_csv(built[1] / "validation_failures.csv")
    assert {"company_id", "field", "issue", "severity"} <= set(fails)
    assert set(fails["severity"]) <= {"CRITICAL", "WARNING", "INFO"}


def test_exploratory_queries_all_run(built):
    sql = (ROOT / "notebooks" / "exploratory_queries.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in sql.split(";") if "SELECT" in s.upper()]
    assert len(statements) == 10
    for stmt in statements:
        q(built[1], stmt)


def test_agtl_typo_is_corrected_to_atgl(built):
    sql = "SELECT COUNT(*) FROM cashflow WHERE company_id = 'ATGL'"
    assert q(built[1], sql)[0][0] == 7
    fixes = pd.read_csv(built[1] / "data_corrections.csv")
    assert fixes.loc[0, "from_ticker"] == "AGTL"
    assert fixes.loc[0, "to_ticker"] == "ATGL"


def test_dq01_halts_the_load(tmp_path, monkeypatch):
    from src.etl import loader

    tables, rej = loader.load_all_with_rejects()
    tables["companies"] = pd.concat(
        [tables["companies"], tables["companies"].head(1)], ignore_index=True
    )
    monkeypatch.setattr(loader, "load_all_with_rejects", lambda: (tables, rej))
    with pytest.raises(RuntimeError, match="DQ-01"):
        loader.build_database(tmp_path / "x.db", out_dir=tmp_path)


def test_connect_enables_foreign_keys(built):
    from src.etl.db import connect

    with connect(built[1] / "test.db") as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
