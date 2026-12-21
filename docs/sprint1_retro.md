# Sprint 1 Retrospective (Days 1-7)

## Delivered
nifty100.db (12 tables), load_audit.csv, validation_failures.csv, exploratory_queries.sql,
normaliser / loader / validator, 100+ unit and integration tests.

## What went well
- Real-data profiling on Day 2 found formats the spec did not list (Mar 2016 9m, TTM, 2024.5).
- "Keep last" for duplicate cash-flow rows was verified against the pre-computed financial_ratios table (11 of 11 match).

## Problems and decisions
| # | Finding | Decision |
|---|---------|----------|
| 1 | 100 TTM rows in P&L are not fiscal years | Rejected (DQ-07), logged to parse_failures.csv |
| 2 | 9 tickers (WIPRO, VEDL, ZOMATO ...) absent from companies | Orphan rows rejected (DQ-03) |
| 3 | Spec says 10 tables; the 12 source files need 12 | 12 tables created |
| 4 | Sectors file has 10 broad sectors (spec: 11), Financials = 23 (spec: 19) | Use the data; update gate wording |
| 5 | 83 companies have a Sep-2024 half-year balance sheet with no P&L | Kept in DB; ratio engine must pair P&L and BS on the same year |
| 6 | SBIN has no balance sheet, ATGL has no cash flow in the source | Logged under DQ-16; ratios will be None |
| 7 | 1,073 clean P&L rows, so financial_ratios cannot reach the >= 1,100 gate (AC-04) | Raise with team lead; propose gate >= 1,000 |
| 8 | black blocked by Windows Application Control | ruff format used instead |

## Carry-forward to Sprint 2
Use matched annual P&L/BS years. Treat SBIN/ATGL gaps as None, not zero.
