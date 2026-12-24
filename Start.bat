@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
powershell -NoProfile -Command "try { $r=Invoke-RestMethod http://127.0.0.1:8741/status -TimeoutSec 4; if ($r.model -eq 'qwen2.5:1.5b') { Start-Process 'http://127.0.0.1:8741'; exit 0 } } catch {} exit 1"
if not errorlevel 1 exit /b
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" python -m venv .venv
if not exist "%PY%" goto fail
"%PY%" -c "import flask,pymupdf,docx,openpyxl,waitress" 2>nul
if errorlevel 1 (
 "%PY%" -m pip install -r requirements.txt
 if errorlevel 1 goto fail
)
where ollama >nul 2>&1
if not errorlevel 1 (
 powershell -NoProfile -Command "try { Invoke-RestMethod http://127.0.0.1:11434/api/tags -TimeoutSec 2 | Out-Null } catch { Start-Process ollama -ArgumentList 'serve' -WindowStyle Hidden; Start-Sleep 3 }"
)
echo CVStruct - http://127.0.0.1:8741
echo Keep this window open. Press Ctrl+C to stop.
"%PY%" app.py
if errorlevel 1 goto fail
exit /b
:fail
echo Check Python 3.12, dependencies and port 8741. See README.md
pause
