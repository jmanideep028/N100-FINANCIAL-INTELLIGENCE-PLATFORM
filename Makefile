.PHONY: review format lint setup check load ratios test report dashboard api clean

setup:
	python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

check:
	python scripts/check_setup.py

load:
	python -m src.etl.loader

ratios:
	python -m src.analytics.build_ratios

test:
	python -m pytest tests/ --html=reports/pytest_report.html --self-contained-html

report:
	python -m src.reports.tearsheet && python -m src.reports.sector_report && python -m src.reports.portfolio_report

dashboard:
	python -m streamlit run src/dashboard/app.py --server.port 8501

api:
	python -m uvicorn src.api.main:app --port 8000

clean:
	find . -name '*.pyc' -delete
	find . -name '__pycache__' -type d -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache .coverage

format:
	python -m ruff format src/ tests/

lint:
	python -m ruff check src/ tests/

review:
	python -m src.etl.review
