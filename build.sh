#!/usr/bin/env bash
# Gera dist/Sentinela (Linux). Precisa de: python3, python3-venv, python3-tk.
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt pyinstaller
.venv/bin/python -m unittest discover -s tests
[ -f icone.png ] || .venv/bin/python ferramentas/gerar_icone.py
.venv/bin/pyinstaller --noconfirm --onefile --windowed --name Sentinela \
  --add-data "icone.png:." --add-data "icone.ico:." app.py
echo
echo "Pronto: $(pwd)/dist/Sentinela"
