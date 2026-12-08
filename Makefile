PYTHON ?= python3
COMPOSE ?= docker compose

.PHONY: configure setup run clean package db-up db-down

configure:
	$(PYTHON) setup_env.py

db-up: configure
	$(COMPOSE) up -d

db-down:
	$(COMPOSE) down

setup:
	python3 -m venv venv
	. venv/bin/activate && pip install --upgrade pip && pip install -r requirements.txt

run:
	. venv/bin/activate && python main.py

clean:
	rm -rf venv build dist __pycache__ *.spec

package:
	. venv/bin/activate && pip install pyinstaller && \
	pyinstaller --noconfirm --windowed --name "Cotizador Hielo Husky" main.py
