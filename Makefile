# Canonical command interface. Every target runs through Docker Compose.
COMPOSE ?= docker compose
BACKEND_RUN = $(COMPOSE) run --rm backend
BACKEND_RUN_ISOLATED = $(COMPOSE) run --rm --no-deps backend
FRONTEND_RUN_ISOLATED = $(COMPOSE) run --rm --no-deps frontend
# The architecture graph reads the whole repository (compose.yaml, frontend/), mounted read-only.
DOCS_DIAGRAM_RUN = $(COMPOSE) run --rm --no-deps -v "$(CURDIR):/repo:ro" backend python -m config.cli build-architecture-graph --repo-root /repo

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
migrate: ## Apply the Alembic revisions of every context (ADR 0015)
	$(BACKEND_RUN) python -m config.migrate

.PHONY: staff-user
staff-user: ## Create a staff account for /docs-diagram: make staff-user email=you@example.com name="Your Name"
	$(BACKEND_RUN) python -m config.cli create-staff-user --email "$(email)" --full-name "$(name)"

.PHONY: kafka-topics
kafka-topics: ## Create the Kafka topics of the declared event contracts (idempotent)
	$(BACKEND_RUN) python -m config.cli ensure-kafka-topics

.PHONY: revision
revision: ## Autogenerate an Alembic revision for a context: make revision context=inventory m="add x"
	$(BACKEND_RUN) alembic revision --autogenerate --head=$(context)@head -m "$(m)"

.PHONY: backend-shell
backend-shell: ## Open a Python shell in the backend container
	$(BACKEND_RUN) python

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
ci: lint typecheck import-contracts docs-diagram-check test ## Run the checks expected in CI, sequentially
