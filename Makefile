# Common development commands. Run `make help` for the list.
# Every target runs from the repository root and works on Linux and macOS.

PY ?= backend/.venv/bin/python
NPM ?= npm --prefix frontend

.DEFAULT_GOAL := help
.PHONY: help setup env dev qwen test test-release typecheck build check

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  make %-13s %s\n", $$1, $$2}'

setup: ## Create backend/.venv with Python 3.12 and install backend + frontend dependencies
	@if command -v uv >/dev/null 2>&1; then \
		uv venv --python 3.12 backend/.venv && \
		uv pip install --python $(PY) -r backend/requirements.txt; \
	else \
		python3 -m venv backend/.venv && \
		$(PY) -m pip install -r backend/requirements.txt; \
	fi
	$(NPM) ci

env: ## Create .env from .env.example (skips if .env exists)
	@if [ -e .env ]; then echo ".env already exists; leaving it unchanged."; exit 0; fi; \
	umask 077; cp .env.example .env; \
	echo "Created .env (mode 600). Set CICADA_AI_MODE=demo to try it without a model."

dev: ## Run web (:3000), API (:8000) and document worker together; Ctrl+C stops all
	./scripts/dev.sh

qwen: ## Start or reuse local Ollama and pull the Qwen3 model (OLLAMA_MODEL, default qwen3:4b)
	$(PY) scripts/local_qwen.py

test: ## Run backend tests (offline, fake model provider)
	cd backend && .venv/bin/python -m pytest -q

test-release: ## Run the offline release-packaging tests
	$(PY) -m unittest discover -s scripts/tests

typecheck: ## Type-check the frontend
	$(NPM) run typecheck

build: ## Build the frontend for production
	$(NPM) run build -- --webpack

check: test test-release typecheck build ## Run every offline check
