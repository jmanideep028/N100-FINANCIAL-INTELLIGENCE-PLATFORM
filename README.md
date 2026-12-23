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

## Dashboard
Run: `python -m streamlit run src/dashboard/app.py` (http://localhost:8501)
Valuation: `python -m src.analytics.valuation`

1. Home: summary tiles, sector donut, top 5 by score.
2. Profile: company details, KPIs, charts, pros and cons.
3. Screener: presets, sliders, CSV download.
4. Peers: radar chart and peer group table.
5. Trends: up to 3 metrics with yearly change.
6. Sectors: bubble chart and median KPIs.
7. Capital: treemap of allocation patterns.
8. Reports: annual report links.

Market cap, valuation multiples and stock prices are SIMULATED.
