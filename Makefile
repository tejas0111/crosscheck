PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,$(shell command -v python || echo python3))
export PYTHONPATH := src$(if $(PYTHONPATH),:$(PYTHONPATH))

.PHONY: help install test lint type typecheck check coverage verify docs-pages clean
.PHONY: run serve docker mutate scale bench demo-oracle demo-online

help:
	@printf '%s\n' 'Crosscheck — make <target>' \
	  '  install                  Set up .venv with development dependencies (uv)' \
	  '  lint / type / test       Run Ruff, mypy (alias: typecheck), or pytest' \
	  '  check / coverage         Run all three checks or pytest with coverage' \
	  '  verify                   Run scripts/verify.sh including protocol and MCP checks' \
	  '  docs-pages               Rebuild the static site in build/pages/' \
	  '  run                      Ask a sample question' \
	  '  demo-oracle / demo-online  Run the oracle or scripted HTTP demo' \
	  '  serve / docker           Start the server locally or via Docker Compose' \
	  '  mutate / scale / bench   Run mutation tests, scaling experiments, or benchmarks' \
	  '  clean                    Remove local Ruff, mypy, and pytest caches'

install:
	@test -x .venv/bin/python || uv venv .venv
	uv pip install --python .venv/bin/python -e ".[dev]"

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check src tests scripts

type: typecheck

typecheck:
	$(PYTHON) -m mypy src

check: lint typecheck test

coverage:
	$(PYTHON) -m pytest --cov=crosscheck --cov-report=term-missing

verify:
	PYTHON="$(PYTHON)" bash scripts/verify.sh

docs-pages:
	$(PYTHON) scripts/build_pages.py --out build/pages

demo-oracle:
	$(PYTHON) scripts/oracle_demo.py

demo-online:
	$(PYTHON) scripts/online_demo.py

run:
	$(PYTHON) -m crosscheck.cli run "What was net revenue in Q3 for enterprise customers?"

serve:
	$(PYTHON) -m crosscheck.cli serve --port 8000

docker:
	docker compose up --build

mutate:
	$(PYTHON) scripts/mutate.py

scale:
	$(PYTHON) scripts/scale.py

bench:
	$(PYTHON) scripts/bench.py

clean:
	rm -rf -- .ruff_cache .mypy_cache .pytest_cache
