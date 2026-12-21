# Day 6: Manual Data Quality Review

Companies reviewed: TCS, HDFCBANK, RELIANCE, SUNPHARMA, TATASTEEL

| ticker    | table         |   source_rows |   db_rows |   matched |   value_mismatches | first_year   | last_year   | under_5_years   |
|:----------|:--------------|--------------:|----------:|----------:|-------------------:|:-------------|:------------|:----------------|
| TCS       | profitandloss |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| TCS       | balancesheet  |            13 |        13 |        13 |                  0 | 2013-03      | 2024-09     | False           |
| TCS       | cashflow      |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| HDFCBANK  | profitandloss |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| HDFCBANK  | balancesheet  |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| HDFCBANK  | cashflow      |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| RELIANCE  | profitandloss |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| RELIANCE  | balancesheet  |            13 |        13 |        13 |                  0 | 2013-03      | 2024-09     | False           |
| RELIANCE  | cashflow      |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| SUNPHARMA | profitandloss |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| SUNPHARMA | balancesheet  |            13 |        13 |        13 |                  0 | 2013-03      | 2024-09     | False           |
| SUNPHARMA | cashflow      |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| TATASTEEL | profitandloss |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |
| TATASTEEL | balancesheet  |            13 |        13 |        13 |                  0 | 2013-03      | 2024-09     | False           |
| TATASTEEL | cashflow      |            12 |        12 |        12 |                  0 | 2013-03      | 2024-03     | False           |

## Coverage (gate AC-02)
- Companies with >= 10 years in P&L, BS and CF: 84 / 92 (91%)
- Companies with < 5 years in any statement: 2
  - JIOFIN: P&L 2, BS 3, CF 2
  - SBIN: P&L 12, BS 0, CF 12

Value mismatches across all 5 companies: 0 -> **PASS**