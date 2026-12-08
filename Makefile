.PHONY: help install sync run run-normal shell routes health test test-quiet test-verbose test-report test-cov test-html open-report open-cov build build-clean publish-test lint lint-fix format clean

APP  ?= app
HOST ?= 127.0.0.1
PORT ?= 5000
JUNIT_XML ?= report.xml
HTML_REPORT ?= report.html
COVERAGE_HTML ?= htmlcov/index.html

# Open HTML in the default browser.
# Windows: start  |  macOS: open  |  Ubuntu/Linux: xdg-open
# Do not call `start` on Linux — that name is Windows-only (and means something else in bash).
ifeq ($(OS),Windows_NT)
  BROWSER_OPEN ?= start
else
  UNAME_S := $(shell uname -s 2>/dev/null || echo Unknown)
  ifeq ($(UNAME_S),Darwin)
    BROWSER_OPEN ?= open
  else
    BROWSER_OPEN ?= xdg-open
  endif
endif

help: ## Show available targets
	@echo "Targets:"
	@echo "  make install      - Sync project + dev dependencies"
	@echo "  make sync         - Alias for install"
	@echo "  make run          - Start Flask in debug mode"
	@echo "  make run-normal   - Start Flask without debug (no traceback pages)"
	@echo "  make shell        - Interactive Flask shell (app context + .env)"
	@echo "  make routes       - List registered routes"
	@echo "  make health       - GET /health (HTTPie)"
	@echo "  make test         - Run pytest"
	@echo "  make test-quiet   - Run pytest -q (quiet summary)"
	@echo "  make test-verbose - Run pytest -v -s (names + print output)"
	@echo "  make test-report  - Run pytest and write JUnit XML ($(JUNIT_XML))"
	@echo "  make test-cov     - Coverage for app/ (terminal + htmlcov/)"
	@echo "  make test-html    - HTML pass/fail report ($(HTML_REPORT))"
	@echo "  make open-report  - Open $(HTML_REPORT) in browser ($(BROWSER_OPEN))"
	@echo "  make open-cov     - Open $(COVERAGE_HTML) in browser ($(BROWSER_OPEN))"
	@echo "  make build        - Build wheel + sdist into dist/ (uv build)"
	@echo "  make build-clean  - Remove dist/ build artifacts"
	@echo "  make publish-test - Upload dist/* to TestPyPI (needs UV_PUBLISH_TOKEN)"
	@echo "  make lint         - Lint with ruff (report only)"
	@echo "  make lint-fix    - Lint with ruff and auto-fix"
	@echo "  make format       - Format with ruff (app + tests)"
	@echo "  make clean        - Remove caches"

install sync: ## Install/sync dependencies (incl. dev)
	uv sync --group dev

run: ## Run the Flask app (debug) with .env
# 	uv run flask --app app run --debug
	uv run --env-file .env flask --app $(APP) run --debug --host $(HOST) --port $(PORT)

run-normal: ## Run the Flask app without debug
	uv run --env-file .env flask --app $(APP) run --host $(HOST) --port $(PORT)

shell: ## Interactive Flask shell with app context + .env
	uv run --env-file .env flask --app $(APP) shell

routes: ## Show Flask routes
	uv run flask --app $(APP) routes

health: ## Hit the /health endpoint
	http http://$(HOST):$(PORT)/health

test: ## Run tests
	uv run pytest

test-quiet: ## Run tests quietly (summary only)
	uv run pytest -q

test-verbose: ## Run tests with verbose names + show print()
	uv run pytest -v -s

# JUnit XML = CI report format named after Java's JUnit; pytest just emits the same shape (still Python).
test-report: ## Run tests and write JUnit XML report
	uv run pytest --junitxml=$(JUNIT_XML)

# term-missing = table in terminal; html = open htmlcov/index.html in a browser
test-cov: ## Coverage for app/ — terminal missing lines + HTML in htmlcov/
	uv run pytest --cov=app --cov-report=term-missing --cov-report=html

# self-contained-html = one shareable report.html (pass/fail), not coverage
test-html: ## HTML pass/fail page (pytest-html)
	uv run pytest --html=$(HTML_REPORT) --self-contained-html

# Needs a real browser (pytest-html uses JavaScript). Run make test-html / test-cov first.
open-report: ## Open pytest-html report in default browser
	$(BROWSER_OPEN) $(HTML_REPORT)

open-cov: ## Open coverage HTML report in default browser
	$(BROWSER_OPEN) $(COVERAGE_HTML)

# Wheel (.whl) ≈ jar-like installable bundle of the `app` package (see README).
build: ## Build wheel + sdist into dist/
	uv build
	@echo "Artifacts:"
	@uv run python -c "from pathlib import Path; [print(' ', p) for p in sorted(Path('dist').glob('*'))]"

build-clean: ## Remove dist/ (built wheels/sdists)
	uv run python -c "from pathlib import Path; import shutil; shutil.rmtree('dist', ignore_errors=True); print('dist/ removed')"

# Practice upload only — NOT real PyPI. Set UV_PUBLISH_TOKEN from test.pypi.org first.
# Docs: README → "uv publish in detail (especially TestPyPI)"
publish-test: ## Upload dist/* to TestPyPI (https://test.pypi.org)
	uv publish --publish-url https://test.pypi.org/legacy/

lint: ## Lint with ruff (report only)
	uv run ruff check .

lint-fix: ## Lint with ruff and auto-fix what it can
	uv run ruff check . --fix

format: ## Format with ruff (app + tests)
	uv run ruff format app tests

clean: ## Remove Python/pytest/ruff caches and test reports
	uv run python -c "from pathlib import Path; import shutil; \
paths = list(Path('.').rglob('__pycache__')) + [Path('.pytest_cache'), Path('.ruff_cache'), Path('htmlcov'), Path('dist')]; \
[shutil.rmtree(p, ignore_errors=True) for p in paths]; \
[p.unlink(missing_ok=True) for p in [Path('report.xml'), Path('report.html'), Path('.coverage')]]"
