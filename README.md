# Nifty 100 Financial Intelligence Platform

92 companies | 12 datasets | 45-day build. All money in INR Crore.
stock_prices and market_cap are SIMULATED - label them in every dashboard/report.

## Quick start
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp config/.env.template .env
    python scripts/check_setup.py

## Make targets
setup, check, load, ratios, test, report, dashboard, api, clean

## Rules
- Core Excel files: pd.read_excel(path, header=1); supplementary: header=0
- Normalise company_id: strip + upper before every join
- Run `make test` before every commit (0 failures)
