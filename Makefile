PYTHON ?= python3
VENV ?= venv
PYTHON_BIN := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
COMPOSE_FILE := docker-compose.yml
COMPOSE ?= docker compose

POSTGRES_USER ?= husky
POSTGRES_DB ?= huskydb
PROJECT_DEV ?= husky-dev
PROJECT_PROD ?= husky-prod

.PHONY: configure setup run clean package db-up-dev db-down-dev db-logs-dev db-shell-dev db-up-prod db-down-prod db-logs-prod db-shell-prod

configure:
	$(PYTHON) setup_env.py

setup:
	$(PYTHON) -m venv $(VENV)
	$(PYTHON_BIN) -m pip install --upgrade pip
	$(PIP) install -r requirements.txt

run:
	@if [ ! -x "$(PYTHON_BIN)" ]; then \
		echo ">> Ejecuta 'make setup' primero para crear el entorno virtual"; \
		exit 1; \
	fi
	$(PYTHON_BIN) main.py

clean:
	rm -rf $(VENV) build dist
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	find . -type f -name "*.py[co]" -delete

package:
	@$(PYTHON_BIN) -m pip install pyinstaller
	@$(PYTHON_BIN) -m PyInstaller --noconfirm --windowed --name "Cotizador Hielo Husky" main.py

# --- Docker helpers ---

db-up-dev: configure
	$(COMPOSE) -p $(PROJECT_DEV) -f $(COMPOSE_FILE) up --build -d

db-down-dev:
	$(COMPOSE) -p $(PROJECT_DEV) -f $(COMPOSE_FILE) down

db-logs-dev:
	$(COMPOSE) -p $(PROJECT_DEV) -f $(COMPOSE_FILE) logs -f

db-shell-dev:
	$(COMPOSE) -p $(PROJECT_DEV) -f $(COMPOSE_FILE) exec postgres psql -U $(POSTGRES_USER) -d $(POSTGRES_DB)

# Targets para un entorno adicional (ej. producción)

db-up-prod: configure
	$(COMPOSE) -p $(PROJECT_PROD) -f $(COMPOSE_FILE) up --build -d

db-down-prod:
	$(COMPOSE) -p $(PROJECT_PROD) -f $(COMPOSE_FILE) down

db-logs-prod:
	$(COMPOSE) -p $(PROJECT_PROD) -f $(COMPOSE_FILE) logs -f

db-shell-prod:
	$(COMPOSE) -p $(PROJECT_PROD) -f $(COMPOSE_FILE) exec postgres psql -U $(POSTGRES_USER) -d $(POSTGRES_DB)
