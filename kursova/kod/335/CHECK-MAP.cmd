@echo off
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if exist "%PY%" ("%PY%" run.py --check) else (py -3 run.py --check)
pause
