.PHONY: format lint test check

format:
	ruff format .

lint:
	ruff check .

test:
	PYTHONPATH=src pytest

check: lint test
