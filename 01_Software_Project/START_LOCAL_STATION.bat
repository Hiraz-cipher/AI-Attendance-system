@echo off
cd /d "%~dp0"
set TF_USE_LEGACY_KERAS=1
if exist .venv\Scripts\python.exe (
 .venv\Scripts\python.exe app.py
) else (
 py -3.12 app.py
)
pause
