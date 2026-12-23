.PHONY: install test lint typecheck check verify run serve docker mutate scale bench

install:
	uv venv .venv
	uv pip install --python .venv/bin/python -e ".[dev]"

test:
	.venv/bin/python -m pytest

lint:
	.venv/bin/ruff check src tests scripts

typecheck:
	.venv/bin/mypy src

check: lint typecheck test

coverage:
	.venv/bin/python -m pytest --cov=crosscheck --cov-report=term-missing

verify:
	bash scripts/verify.sh

run:
	.venv/bin/crosscheck run "What was net revenue in Q3 for enterprise customers?"

serve:
	.venv/bin/crosscheck serve --port 8000

docker:
	docker compose up --build

mutate:
	.venv/bin/python scripts/mutate.py

scale:
	.venv/bin/python scripts/scale.py

bench:
	.venv/bin/python scripts/bench.py
