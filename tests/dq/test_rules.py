"""One unit test per DQ rule: each crafts data that violates exactly that rule."""

import pandas as pd

from src.etl import validator as dq

PL_OK = {
    "company_id": "X",
    "year": "2023-03",
    "sales": 100.0,
    "operating_profit": 20.0,
    "opm_percentage": 20.0,
    "tax_percentage": 25.0,
    "dividend_payout": 40.0,
    "net_profit": 10.0,
    "eps": 2.0,
}
BS_OK = {
    "company_id": "X",
    "year": "2023-03",
    "total_assets": 1000.0,
    "total_liabilities": 1000.0,
    "fixed_assets": 100.0,
}
CF_OK = {
    "company_id": "X",
    "year": "2023-03",
    "operating_activity": 100.0,
    "investing_activity": -50.0,
    "financing_activity": -30.0,
    "net_cash_flow": 20.0,
}


def pl(**kw):
    return pd.DataFrame([{**PL_OK, **kw}])


def bs(**kw):
    return pd.DataFrame([{**BS_OK, **kw}])


def cf(**kw):
    return pd.DataFrame([{**CF_OK, **kw}])


def check(res, rule, severity, n=1):
    assert len(res) == n
    assert set(res["rule_id"]) == {rule}
    assert set(res["severity"]) == {severity}


def test_dq01_duplicate_company_id():
    check(
        dq.dq01_company_pk(pd.DataFrame({"id": ["TCS", "TCS"]})), "DQ-01", "CRITICAL", 2
    )


def test_dq02_duplicate_year_keep_last():
    df = pd.concat([pl(), pl(sales=200.0)], ignore_index=True)
    res = dq.dq02_annual_pk(df, "profitandloss")
    check(res, "DQ-02", "CRITICAL")
    assert "conflicting" in res["issue"].iloc[0]


def test_dq03_orphan_company():
    check(
        dq.dq03_fk_integrity(pl(company_id="ZZZ"), "profitandloss", {"X"}),
        "DQ-03",
        "CRITICAL",
    )


def test_dq04_balance_sheet_imbalance():
    check(dq.dq04_bs_balance(bs(total_liabilities=1020.0)), "DQ-04", "WARNING")


def test_dq05_opm_mismatch():
    check(dq.dq05_opm_crosscheck(pl(opm_percentage=35.0)), "DQ-05", "WARNING")


def test_dq06_zero_sales_non_bank():
    check(dq.dq06_positive_sales(pl(sales=0.0)), "DQ-06", "WARNING")
    assert dq.dq06_positive_sales(pl(sales=0.0), exclude_ids={"X"}).empty


def test_dq07_bad_year_format():
    check(dq.dq07_year_format(pl(year="garbage"), "profitandloss"), "DQ-07", "CRITICAL")


def test_dq08_bad_ticker():
    check(
        dq.dq08_ticker_format(pl(company_id="A"), "profitandloss"), "DQ-08", "CRITICAL"
    )


def test_dq09_net_cash_mismatch():
    check(dq.dq09_net_cash(cf(net_cash_flow=500.0)), "DQ-09", "WARNING")
    assert dq.fix_net_cash(cf(net_cash_flow=500.0))["net_cash_flow"].iloc[0] == 20.0


def test_dq10_negative_fixed_assets():
    check(dq.dq10_fixed_assets(bs(fixed_assets=-5.0)), "DQ-10", "WARNING")
    assert dq.fix_fixed_assets(bs(fixed_assets=-5.0))["fixed_assets"].iloc[0] == 0


def test_dq11_tax_out_of_range():
    check(dq.dq11_tax_range(pl(tax_percentage=75.0)), "DQ-11", "WARNING")


def test_dq12_dividend_over_200():
    check(dq.dq12_dividend_cap(pl(dividend_payout=250.0)), "DQ-12", "WARNING")


def test_dq13_malformed_url():
    docs = pd.DataFrame(
        {
            "company_id": ["X", "X"],
            "Year": [2023, 2024],
            "Annual_Report": [None, "not-a-url"],
        }
    )
    check(dq.dq13_url_validity(docs), "DQ-13", "WARNING", 2)


def test_dq14_eps_sign():
    check(dq.dq14_eps_sign(pl(net_profit=50.0, eps=-1.0)), "DQ-14", "WARNING")


def test_dq15_strict_balance_is_info():
    check(dq.dq15_strict_balance(bs(total_liabilities=999.0)), "DQ-15", "INFO")


def test_dq16_coverage_under_five_years():
    tables = {
        n: pd.DataFrame(
            {"company_id": ["X"] * 3, "year": ["2021-03", "2022-03", "2023-03"]}
        )
        for n in ("profitandloss", "balancesheet", "cashflow")
    }
    check(dq.dq16_coverage(tables, {"X"}), "DQ-16", "WARNING", 3)


def test_clean_rows_trigger_nothing():
    assert dq.dq04_bs_balance(bs()).empty and dq.dq05_opm_crosscheck(pl()).empty
    assert dq.dq09_net_cash(cf()).empty and dq.dq14_eps_sign(pl()).empty


class _Resp:
    def __init__(self, code):
        self.status_code = code

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_probe_url_falls_back_to_get_when_head_rejected(monkeypatch):
    import requests

    monkeypatch.setattr(requests, "head", lambda *a, **k: _Resp(405))
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Resp(200))
    assert dq.probe_url("https://example.com/a.pdf") == "200"


def test_probe_url_reports_real_404_and_errors(monkeypatch):
    import requests

    monkeypatch.setattr(requests, "head", lambda *a, **k: _Resp(404))
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Resp(404))
    assert dq.probe_url("https://example.com/missing.pdf") == "404"

    def boom(*a, **k):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(requests, "head", boom)
    assert dq.probe_url("https://example.com/x") == "ConnectionError"


def test_dq13_flags_http_failures_without_warnings():
    docs = pd.DataFrame(
        {
            "company_id": ["X", "X"],
            "Year": [2023, 2024],
            "Annual_Report": ["https://a/ok.pdf", "https://a/dead.pdf"],
        }
    )
    res = dq.dq13_url_validity(
        docs, {"https://a/ok.pdf": True, "https://a/dead.pdf": False}
    )
    check(res, "DQ-13", "WARNING")
