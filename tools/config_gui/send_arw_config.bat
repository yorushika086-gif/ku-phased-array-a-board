@echo off
cd /d "%~dp0"
set PY=C:\Users\singzhao\AppData\Local\Programs\Python\Python315\python.exe
if not exist "%PY%" set PY=C:\Users\singzhao\.workbuddy\binaries\python\versions\3.13.12\python3.exe
if not exist "%PY%" (
  echo Python not found: %PY%
  pause
  exit /b 1
)
set /p PORT=COM port (Enter for COM3): 
if "%PORT%"=="" set PORT=COM3
echo.
echo === Dry run: preview %PORT% ===
"%PY%" send_arw_config.py --port %PORT% --dry-run
echo.
set /p GO=Dry run OK. Type y to send for real, anything else to quit: 
if /i "%GO%"=="y" (
  echo.
  echo === Sending to %PORT% ===
  "%PY%" send_arw_config.py --port %PORT%
)
echo.
pause
