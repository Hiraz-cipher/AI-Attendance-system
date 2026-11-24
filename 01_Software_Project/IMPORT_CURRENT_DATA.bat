@echo off
cd /d "%~dp0"
py -3.12 tools\import_station_data.py
pause
