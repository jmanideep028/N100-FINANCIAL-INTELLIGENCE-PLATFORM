-- Nifty 100 Financial Intelligence Platform: SQLite schema (Sprint 1, Day 4)
-- 12 tables, one per source file. All money in INR Crore.
-- stock_prices and market_cap are SIMULATED datasets.
PRAGMA foreign_keys = ON;

CREATE TABLE companies (
    id              TEXT PRIMARY KEY CHECK (length(id) BETWEEN 2 AND 12),
    company_logo    TEXT,
    company_name    TEXT NOT NULL,
    chart_link      TEXT,
    about_company   TEXT,
    website         TEXT,
    nse_profile     TEXT,
    bse_profile     TEXT,
    face_value      REAL,
    book_value      REAL,
    roce_percentage REAL,
    roe_percentage  REAL
);

CREATE TABLE sectors (
    id                  INTEGER PRIMARY KEY,
    company_id          TEXT NOT NULL UNIQUE REFERENCES companies (id),
    broad_sector        TEXT NOT NULL,
    sub_sector          TEXT,
    index_weight_pct    REAL,
    market_cap_category TEXT
);

CREATE TABLE profitandloss (
    id                INTEGER,
    company_id        TEXT NOT NULL REFERENCES companies (id),
    year              TEXT NOT NULL
                      CHECK (year GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    sales             REAL,
    expenses          REAL,
    operating_profit  REAL,
    opm_percentage    REAL,
    other_income      REAL,
    interest          REAL,
    depreciation      REAL,
    profit_before_tax REAL,
    tax_percentage    REAL,
    net_profit        REAL,
    eps               REAL,
    dividend_payout   REAL,
    PRIMARY KEY (company_id, year)
);

CREATE TABLE balancesheet (
    id                INTEGER,
    company_id        TEXT NOT NULL REFERENCES companies (id),
    year              TEXT NOT NULL
                      CHECK (year GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    equity_capital    REAL,
    reserves          REAL,
    borrowings        REAL,
    other_liabilities REAL,
    total_liabilities REAL,
    fixed_assets      REAL CHECK (fixed_assets IS NULL OR fixed_assets >= 0),
    cwip              REAL,
    investments       REAL,
    other_asset       REAL,
    total_assets      REAL,
    PRIMARY KEY (company_id, year)
);

CREATE TABLE cashflow (
    id                 INTEGER,
    company_id         TEXT NOT NULL REFERENCES companies (id),
    year               TEXT NOT NULL
                       CHECK (year GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    operating_activity REAL,
    investing_activity REAL,
    financing_activity REAL,
    net_cash_flow      REAL,
    PRIMARY KEY (company_id, year)
);

CREATE TABLE analysis (
    id                       INTEGER PRIMARY KEY,
    company_id               TEXT NOT NULL REFERENCES companies (id),
    compounded_sales_growth  TEXT,
    compounded_profit_growth TEXT,
    stock_price_cagr         TEXT,
    roe                      TEXT
);

CREATE TABLE documents (
    id            INTEGER PRIMARY KEY,
    company_id    TEXT NOT NULL REFERENCES companies (id),
    Year          INTEGER NOT NULL,
    Annual_Report TEXT,
    is_url_valid  INTEGER,  -- NULL = not checked; filled by --check-urls (DQ-13)
    UNIQUE (company_id, Year)
);

CREATE TABLE prosandcons (
    id         INTEGER PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies (id),
    pros       TEXT,
    cons       TEXT
);

-- SIMULATED dataset
CREATE TABLE stock_prices (
    id             INTEGER PRIMARY KEY,
    company_id     TEXT NOT NULL REFERENCES companies (id),
    date           TEXT NOT NULL,
    open_price     REAL,
    high_price     REAL,
    low_price      REAL,
    close_price    REAL,
    volume         INTEGER,
    adjusted_close REAL,
    UNIQUE (company_id, date)
);

-- SIMULATED dataset
CREATE TABLE market_cap (
    id                     INTEGER,
    company_id             TEXT NOT NULL REFERENCES companies (id),
    year                   INTEGER NOT NULL,
    market_cap_crore       REAL,
    enterprise_value_crore REAL,
    pe_ratio               REAL,
    pb_ratio               REAL,
    ev_ebitda              REAL,
    dividend_yield_pct     REAL,
    PRIMARY KEY (company_id, year)
);

CREATE TABLE financial_ratios (
    id                          INTEGER,
    company_id                  TEXT NOT NULL REFERENCES companies (id),
    year                        TEXT NOT NULL
                                CHECK (year GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    net_profit_margin_pct       REAL,
    operating_profit_margin_pct REAL,
    return_on_equity_pct        REAL,
    debt_to_equity              REAL,
    interest_coverage           REAL,
    asset_turnover              REAL,
    free_cash_flow_cr           REAL,
    capex_cr                    REAL,
    earnings_per_share          REAL,
    book_value_per_share        REAL,
    dividend_payout_ratio_pct   REAL,
    total_debt_cr               REAL,
    cash_from_operations_cr     REAL,
    PRIMARY KEY (company_id, year)
);

CREATE TABLE peer_groups (
    id              INTEGER PRIMARY KEY,
    peer_group_name TEXT NOT NULL,
    company_id      TEXT NOT NULL REFERENCES companies (id),
    is_benchmark    INTEGER NOT NULL DEFAULT 0,
    UNIQUE (peer_group_name, company_id)
);

CREATE INDEX idx_pl_company  ON profitandloss (company_id);
CREATE INDEX idx_bs_company  ON balancesheet (company_id);
CREATE INDEX idx_cf_company  ON cashflow (company_id);
CREATE INDEX idx_fr_company  ON financial_ratios (company_id);
CREATE INDEX idx_sp_company  ON stock_prices (company_id);
CREATE INDEX idx_mc_company  ON market_cap (company_id);
CREATE INDEX idx_doc_company ON documents (company_id);
