PY = .venv/bin/python
PYTHON ?= $(or $(shell command -v python3.12),$(firstword $(wildcard $(HOME)/.local/share/uv/python/cpython-3.12-*/bin/python3)),python3.12)
.PHONY: setup index dev held-out serve build lint typecheck test check browser discover
setup:
	"$(PYTHON)" -m venv .venv
	$(PY) -m pip install -r requirements.lock
index:
	$(PY) -m nasa index
discover:
	$(PY) -m nasa.corpus
dev:
	$(PY) -m evals.run --output data/dev-$$(date +%s).json
held-out:
	$(PY) -m evals.run --held-out --output data/test-$$(date +%s).json
serve:
	$(PY) -m nasa serve
build:
	$(PY) -m build --wheel --no-isolation
lint:
	.venv/bin/ruff check nasa evals tests
	.venv/bin/ruff format --check nasa evals tests
	node --check nasa/web/app.js
	node --check tests/browser.cjs
typecheck:
	.venv/bin/mypy nasa evals tests
test:
	$(PY) -m unittest discover -v
check: lint typecheck test build
browser:
	node tests/browser.cjs
