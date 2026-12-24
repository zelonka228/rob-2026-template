@echo off
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if exist "%PY%" ("%PY%" launch_trial4_fast.py) else (py -3 launch_trial4_fast.py)
pause
