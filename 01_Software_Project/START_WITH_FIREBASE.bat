@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (
 .venv\Scripts\python.exe tools\start_station.py
) else (
 py -3.12 tools\start_station.py
)
pause
