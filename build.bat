@echo off
rem Gera dist\Sentinela.exe (Windows)
cd /d "%~dp0"
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install -q -r requirements.txt pyinstaller
.venv\Scripts\python -m unittest discover -s tests || exit /b 1
if not exist icone.ico .venv\Scripts\python ferramentas\gerar_icone.py
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --name Sentinela ^
  --icon icone.ico --add-data "icone.ico;." --add-data "icone.png;." app.py
echo.
echo Pronto: %~dp0dist\Sentinela.exe
