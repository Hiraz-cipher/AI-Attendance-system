@echo off
setlocal
cd /d "%~dp0"
set TF_USE_LEGACY_KERAS=1
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" Models\run_saved_detector_comparison.py
) else (
  py -3.12 Models\run_saved_detector_comparison.py
)
set "comparison_exit=%errorlevel%"
echo.
if not "%comparison_exit%"=="0" (
  echo Comparison did not finish successfully. Read the error above and run.json.
) else (
  echo Comparison finished. Open evidence\detector_saved_images for the results.
)
pause
exit /b %comparison_exit%
