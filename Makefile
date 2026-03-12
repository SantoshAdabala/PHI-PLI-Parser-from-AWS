COMPOSE = docker compose -f docker/docker-compose.yaml

.PHONY: help init install run lint format typecheck test check \
        build up down logs clean

help:
	@grep -E '^[a-zA-Z_-]+:.*?##' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

# --- local dev ---
init: ## Bootstrap dev environment (venv, deps, pre-commit)
	python -m venv venv
	venv/bin/pip install --upgrade pip
	venv/bin/pip install -e ".[dev]"
	venv/bin/pre-commit install
	@echo "Done. Activate with: source venv/bin/activate"

install: ## Install dependencies into active venv
	pip install -e ".[dev]"

run: ## Run dev server (reload on change)
	uv run uvicorn src.app.main:app --reload --host 0.0.0.0 --port 8000

lint: ## Run ruff linter
	ruff check src/ tests/

format: ## Run ruff formatter
	ruff format src/ tests/

typecheck: ## Run mypy type checker
	mypy src/

test: ## Run pytest
	pytest tests/ -v

check: lint typecheck test ## Run lint + typecheck + tests in one shot

# --- docker ---
build: ## Build docker images
	$(COMPOSE) build

up: ## Start all services
	$(COMPOSE) up --build

down: ## Stop and remove containers
	$(COMPOSE) down

logs: ## Tail app logs
	$(COMPOSE) logs -f app

# --- misc ---
clean: ## Remove caches, build artifacts, and venv
	find . -not -path "./venv/*" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null; \
	rm -rf .mypy_cache .ruff_cache .pytest_cache dist build *.egg-info
