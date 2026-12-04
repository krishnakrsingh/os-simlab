PY ?= python
VENV_PY = .venv/Scripts/python.exe

.PHONY: install test cov lint check run

install:
	$(PY) -m venv .venv
	$(VENV_PY) -m pip install -r requirements.txt

test:
	$(PY) -m pytest -q

cov:
	$(PY) -m pytest --cov=ossim --cov-report=term-missing

lint:
	$(PY) -m ruff check .

check: lint test

run:
	$(PY) -m streamlit run app/streamlit_app.py
