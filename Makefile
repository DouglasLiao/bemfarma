# Canonical command interface. Every target runs through Docker Compose.
COMPOSE ?= docker compose
BACKEND_RUN = $(COMPOSE) run --rm backend
BACKEND_RUN_ISOLATED = $(COMPOSE) run --rm --no-deps backend
FRONTEND_RUN_ISOLATED = $(COMPOSE) run --rm --no-deps frontend
# The architecture graph reads the whole repository (compose.yaml, frontend/), mounted read-only.
DOCS_DIAGRAM_RUN = $(COMPOSE) run --rm --no-deps -v "$(CURDIR):/repo:ro" backend python manage.py build_architecture_graph --repo-root /repo

.DEFAULT_GOAL := help

.PHONY: help
help: ## List available targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "} {printf "  %-20s %s\n", $$1, $$2}'

.env:
	cp .env.example .env

.PHONY: setup
setup: .env ## Create .env from .env.example (if missing) and build the images
	$(COMPOSE) build

.PHONY: up
up: .env ## Start all services in the background
	$(COMPOSE) up -d

.PHONY: down
down: ## Stop services (keeps the PostgreSQL volume)
	$(COMPOSE) down

.PHONY: ps
ps: ## Show service status
	$(COMPOSE) ps

.PHONY: logs
logs: ## Follow logs (optionally: make logs s=backend)
	$(COMPOSE) logs -f $(s)

.PHONY: migrate
migrate: ## Apply database migrations (Django for unported contexts, then Alembic; ADR 0015)
	$(BACKEND_RUN) python manage.py migrate
	$(BACKEND_RUN) python -m config.migrate

.PHONY: createsuperuser
createsuperuser: ## Create a local staff superuser interactively (Django admin, /docs-diagram)
	$(BACKEND_RUN) python manage.py createsuperuser

.PHONY: kafka-topics
kafka-topics: ## Create the Kafka topics of the declared event contracts (idempotent)
	$(BACKEND_RUN) python manage.py ensure_kafka_topics

.PHONY: revision
revision: ## Autogenerate an Alembic revision for a ported context: make revision context=inventory m="add x"
	$(BACKEND_RUN) alembic revision --autogenerate --head=$(context)@head -m "$(m)"

.PHONY: makemigrations
makemigrations: ## Create migrations (optionally: make makemigrations app=inventory)
	$(BACKEND_RUN) python manage.py makemigrations $(app)

.PHONY: backend-shell
backend-shell: ## Open a Django shell
	$(BACKEND_RUN) python manage.py shell

.PHONY: backend-check
backend-check: ## Run Django system checks
	$(BACKEND_RUN_ISOLATED) python manage.py check

.PHONY: backend-lint
backend-lint: ## Lint and check formatting of the backend (ruff)
	$(BACKEND_RUN_ISOLATED) ruff check .
	$(BACKEND_RUN_ISOLATED) ruff format --check .

.PHONY: backend-format
backend-format: ## Format the backend and apply safe lint fixes (ruff)
	$(BACKEND_RUN_ISOLATED) ruff format .
	$(BACKEND_RUN_ISOLATED) ruff check --fix .

.PHONY: backend-typecheck
backend-typecheck: ## Type-check the backend (mypy, strict)
	$(BACKEND_RUN_ISOLATED) mypy .

.PHONY: import-contracts
import-contracts: ## Check bounded-context import contracts (import-linter)
	$(BACKEND_RUN_ISOLATED) lint-imports

.PHONY: backend-test
backend-test: ## Run backend tests against PostgreSQL
	$(BACKEND_RUN) pytest

.PHONY: test-concurrency
test-concurrency: ## Run only the PostgreSQL concurrency tests
	$(BACKEND_RUN) pytest -m concurrency

.PHONY: docs-diagram
docs-diagram: ## Regenerate the architecture graph served at /docs-diagram (run in every PR)
	$(DOCS_DIAGRAM_RUN)

.PHONY: docs-diagram-check
docs-diagram-check: ## Fail if the committed architecture graph is out of date with the code
	$(DOCS_DIAGRAM_RUN) --check

.PHONY: frontend-lint
frontend-lint: ## Lint the frontend (ESLint, zero warnings)
	$(FRONTEND_RUN_ISOLATED) npm run lint

.PHONY: frontend-typecheck
frontend-typecheck: ## Type-check the frontend (tsc --noEmit)
	$(FRONTEND_RUN_ISOLATED) npm run typecheck

.PHONY: frontend-build
frontend-build: ## Build the frontend for production
	$(FRONTEND_RUN_ISOLATED) npm run build

.PHONY: lint
lint: backend-lint frontend-lint ## Lint backend and frontend

.PHONY: typecheck
typecheck: backend-typecheck frontend-typecheck ## Type-check backend and frontend

.PHONY: test
test: backend-test ## Run all tests

.PHONY: ci
ci: lint typecheck import-contracts backend-check docs-diagram-check test ## Run the checks expected in CI, sequentially
