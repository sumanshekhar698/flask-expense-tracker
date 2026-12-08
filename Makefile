.PHONY: help install sync run run-normal shell routes health test test-verbose lint format clean

APP  ?= app
HOST ?= 127.0.0.1
PORT ?= 5000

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
	@echo "  make test-verbose - Run pytest -v -s (names + print output)"
	@echo "  make lint         - Lint with ruff"
	@echo "  make format       - Format with ruff"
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

test-verbose: ## Run tests with verbose names + show print()
	uv run pytest -v -s

lint: ## Lint with ruff
	uv run ruff check .

format: ## Format with ruff
	uv run ruff format .

clean: ## Remove Python/pytest/ruff caches
	uv run python -c "from pathlib import Path; import shutil; \
paths = list(Path('.').rglob('__pycache__')) + [Path('.pytest_cache'), Path('.ruff_cache')]; \
[shutil.rmtree(p, ignore_errors=True) for p in paths]"
