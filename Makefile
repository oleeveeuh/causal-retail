# Reproducible workflow for the Hillstrom email experiment.
# Full pipeline: make setup acquire db diagnostics test lint typecheck

PY      := .venv/bin/python
PIP     := .venv/bin/pip

.PHONY: help setup acquire db diagnostics week1 week2 week3 extracts test test-fast lint typecheck fmt clean

help:
	@echo "setup        - create .venv and install locked dependencies + dev tools"
	@echo "acquire      - download + checksum-verify raw data into data/raw/"
	@echo "db           - build DuckDB data layer and run the SQL quality gate"
	@echo "diagnostics  - run randomization diagnostics (no treatment contrasts)"
	@echo "week1        - db + diagnostics + tests (design validation)"
	@echo "test         - run full test suite"
	@echo "lint         - ruff check"
	@echo "typecheck    - mypy"
	@echo "clean        - remove generated database and caches"

setup:
	python3.11 -m venv .venv
	$(PIP) install --quiet --upgrade pip
	$(PIP) install --quiet -r requirements-lock.txt
	$(PIP) install --quiet -e ".[dev]"

acquire:
	$(PY) -m hillstrom.acquire

db:
	$(PY) -m hillstrom.db

diagnostics:
	$(PY) -m hillstrom.diagnostics

week1: db diagnostics test lint typecheck

week2:
	$(PY) -m hillstrom.week2

week3:
	$(PY) -m hillstrom.week3

extracts:
	$(PY) -m hillstrom.tableau_extract

test:
	$(PY) -m pytest

test-fast:
	$(PY) -m pytest -x -q

lint:
	.venv/bin/ruff check src tests

typecheck:
	.venv/bin/mypy src

fmt:
	.venv/bin/ruff check --fix src tests

clean:
	rm -f data/processed/hillstrom.duckdb data/processed/hillstrom.duckdb.wal
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage
	find . -name __pycache__ -type d -exec rm -rf {} +
