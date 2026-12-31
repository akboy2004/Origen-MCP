@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PYTHONPATH="
set "PYTHONHOME="
set "ORIGEN_PY="
for %%P in (python.exe) do set "ORIGEN_PY=%%~$PATH:P"
if not defined ORIGEN_PY goto missing
echo Checking the existing local owner bridge. No network by default.
echo Press L to check the known Origen service on 127.0.0.1 port 8767, or O for offline.
"%SystemRoot%\System32\choice.exe" /C OL /N
if errorlevel 3 exit /b 2
if errorlevel 2 goto loop
"%ORIGEN_PY%" -B "%~dp0Core\owner56.py"
goto done
:loop
"%ORIGEN_PY%" -B "%~dp0Core\owner56.py" --local
goto done
:missing
echo Python 3.11+ and the reviewed owner environment are required for these optional checks.
:done
pause
