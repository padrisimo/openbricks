.PHONY: up down logs lint test validate

PROFILE ?= core
SERVICE ?= minio
COMPOSE := docker compose --profile $(PROFILE)
PYTHON ?= $(shell command -v python3.11 2>/dev/null || command -v python3)
VENV := .venv
VENV_BIN := $(VENV)/bin

up:
	$(COMPOSE) up -d

down:
	docker compose down

logs:
	docker compose --profile $(PROFILE) logs -f $(SERVICE)

$(VENV)/.installed-dev: pyproject.toml
	$(PYTHON) -m venv $(VENV)
	$(VENV_BIN)/pip install --upgrade pip >/dev/null
	$(VENV_BIN)/pip install pytest==8.3.5 ruff==0.11.7 sqlfluff==3.4.0 duckdb==1.2.1 >/dev/null
	touch $(VENV)/.installed-dev

lint: $(VENV)/.installed-dev
	$(VENV_BIN)/ruff check .
	$(VENV_BIN)/ruff format --check .
	$(VENV_BIN)/sqlfluff lint sql/

test: $(VENV)/.installed-dev
	$(VENV_BIN)/pytest -q

validate: $(VENV)/.installed-dev
	$(VENV_BIN)/python scripts/validate_sql.py
