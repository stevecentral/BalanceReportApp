@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Missing .venv. Create it and install requirements-build.txt first.
    exit /b 1
)

"%PYTHON%" -m PyInstaller --clean --noconfirm --onedir --windowed --name BalanceReportApp --distpath dist --workpath build app.py
exit /b %errorlevel%
