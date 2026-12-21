-- Sprint 1, Day 7: 10 exploratory queries against data/nifty100.db
-- Run in any SQLite client or: sqlite3 data/nifty100.db < notebooks/exploratory_queries.sql

-- Q1: Row count per table
SELECT 'companies' AS tbl, COUNT(*) AS n FROM companies
UNION ALL SELECT 'sectors', COUNT(*) FROM sectors
UNION ALL SELECT 'profitandloss', COUNT(*) FROM profitandloss
UNION ALL SELECT 'balancesheet', COUNT(*) FROM balancesheet
UNION ALL SELECT 'cashflow', COUNT(*) FROM cashflow
UNION ALL SELECT 'analysis', COUNT(*) FROM analysis
UNION ALL SELECT 'documents', COUNT(*) FROM documents
UNION ALL SELECT 'prosandcons', COUNT(*) FROM prosandcons
UNION ALL SELECT 'stock_prices', COUNT(*) FROM stock_prices
UNION ALL SELECT 'market_cap', COUNT(*) FROM market_cap
UNION ALL SELECT 'financial_ratios', COUNT(*) FROM financial_ratios
UNION ALL SELECT 'peer_groups', COUNT(*) FROM peer_groups;

-- Q2: Companies per broad sector
SELECT broad_sector, COUNT(*) AS companies FROM sectors GROUP BY broad_sector ORDER BY companies DESC;

-- Q3: P&L year coverage per company (first year, last year, number of years)
SELECT company_id, MIN(year) AS first_year, MAX(year) AS last_year, COUNT(*) AS years
FROM profitandloss GROUP BY company_id ORDER BY years, company_id;

-- Q4: Companies with fewer than 5 years in any statement (DQ-16)
SELECT c.id,
       (SELECT COUNT(*) FROM profitandloss WHERE company_id = c.id) AS pl_years,
       (SELECT COUNT(*) FROM balancesheet  WHERE company_id = c.id) AS bs_years,
       (SELECT COUNT(*) FROM cashflow      WHERE company_id = c.id) AS cf_years
FROM companies c
WHERE pl_years < 5 OR bs_years < 5 OR cf_years < 5;

-- Q5: NULL counts in key P&L columns
SELECT SUM(sales IS NULL) AS null_sales, SUM(net_profit IS NULL) AS null_net_profit,
       SUM(eps IS NULL) AS null_eps, SUM(dividend_payout IS NULL) AS null_dividend,
       SUM(operating_profit IS NULL) AS null_op_profit
FROM profitandloss;

-- Q6: Companies with >= 10 years of P&L, BS and CF (gate AC-02 numerator)
SELECT COUNT(*) AS companies_with_10_years FROM companies c
WHERE (SELECT COUNT(*) FROM profitandloss WHERE company_id = c.id) >= 10
  AND (SELECT COUNT(*) FROM balancesheet  WHERE company_id = c.id) >= 10
  AND (SELECT COUNT(*) FROM cashflow      WHERE company_id = c.id) >= 10;

-- Q7: Debt-free companies in their latest balance sheet year
SELECT b.company_id, b.year FROM balancesheet b
WHERE b.borrowings = 0
  AND b.year = (SELECT MAX(year) FROM balancesheet WHERE company_id = b.company_id)
ORDER BY b.company_id;

-- Q8: Top 10 companies by sales in their latest P&L year
SELECT p.company_id, c.company_name, p.year, p.sales
FROM profitandloss p JOIN companies c ON c.id = p.company_id
WHERE p.year = (SELECT MAX(year) FROM profitandloss WHERE company_id = p.company_id)
ORDER BY p.sales DESC LIMIT 10;

-- Q9: Fiscal year-end month distribution (03 = March, 12 = December, ...)
SELECT substr(year, 6, 2) AS month_end, COUNT(*) AS rows_n, COUNT(DISTINCT company_id) AS companies
FROM profitandloss GROUP BY month_end ORDER BY rows_n DESC;

-- Q10: Companies that have P&L rows but no matching balance sheet year
SELECT p.company_id, p.year FROM profitandloss p
LEFT JOIN balancesheet b ON b.company_id = p.company_id AND b.year = p.year
WHERE b.company_id IS NULL ORDER BY p.company_id, p.year;
