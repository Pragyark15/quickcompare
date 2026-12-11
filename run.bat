@echo off
rem Start QuickCompare on http://localhost:8000 (needs Python 3.11+)
cd /d "%~dp0backend"
if not exist .venv python -m venv .venv || goto :fail
.venv\Scripts\python -m pip install -q -r requirements.txt || goto :fail
echo Open http://localhost:8000
.venv\Scripts\python -m uvicorn app.main:app --port 8000
goto :eof
:fail
echo Setup failed. Check that Python 3.11 or newer is installed.
pause
