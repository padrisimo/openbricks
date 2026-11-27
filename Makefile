.PHONY: up down logs lint test validate delta-smoke ingest-postgres

PROFILE ?= core
SERVICE ?= minio
COMPOSE := docker compose --profile $(PROFILE)
SOURCE_COMPOSE := docker compose --profile core --profile source
PYTHON ?= $(shell command -v python3.11 2>/dev/null || command -v python3)
VENV := .venv
VENV_BIN := $(VENV)/bin

up:
	$(COMPOSE) up -d

down:
	docker compose --profile "*" down

logs:
	docker compose --profile $(PROFILE) logs -f $(SERVICE)

$(VENV)/.installed-dev: pyproject.toml
	$(PYTHON) -m venv $(VENV)
	$(VENV_BIN)/pip install --upgrade pip >/dev/null
	$(VENV_BIN)/pip install pytest==8.3.5 ruff==0.11.7 sqlfluff==3.4.0 duckdb==1.2.1 deltalake==0.25.5 pyarrow==21.0.0 >/dev/null
	touch $(VENV)/.installed-dev

lint: $(VENV)/.installed-dev
	$(VENV_BIN)/ruff check .
	$(VENV_BIN)/ruff format --check .
	$(VENV_BIN)/sqlfluff lint sql/

test: $(VENV)/.installed-dev
	$(VENV_BIN)/pytest -q

validate: $(VENV)/.installed-dev
	$(VENV_BIN)/python scripts/validate_sql.py

delta-smoke:
	$(COMPOSE) up -d
	$(COMPOSE) exec -T jupyterlab python /home/jovyan/work/pipelines/delta_smoke.py

ingest-postgres:
	$(SOURCE_COMPOSE) up -d --wait
	$(SOURCE_COMPOSE) exec -T jupyterlab python /home/jovyan/work/pipelines/bronze/postgres_ingest.py
