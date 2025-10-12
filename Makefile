.PHONY: setup run clean package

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
