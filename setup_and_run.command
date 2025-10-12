#!/bin/bash
set -e
cd "$(dirname "$0")"

# 1) Verificar Python 3
if ! command -v python3 >/dev/null 2>&1; then
  echo "❌ No se encontró Python 3. Instálalo y vuelve a intentar."
  exit 1
fi

# 2) Crear/activar venv
if [ ! -d "venv" ]; then
  echo "🧱 Creando entorno virtual (venv)…"
  python3 -m venv venv
fi

# Activar (macOS/Linux)
source "venv/bin/activate"

# 3) Instalar deps
echo "📦 Instalando dependencias…"
pip install --upgrade pip
pip install -r requirements.txt

# 4) Ejecutar app
echo "🚀 Iniciando Cotizador Hielo Husky…"
python main.py
