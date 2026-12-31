@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "NODE_OPTIONS="
set "NODE_PATH="
set "ORIGEN_NODE=%ProgramFiles%\nodejs\node.exe"
if not exist "%ORIGEN_NODE%" for %%N in (node.exe) do set "ORIGEN_NODE=%%~$PATH:N"
if not defined ORIGEN_NODE goto missing
if not exist "%ORIGEN_NODE%" goto missing
set "ORIGEN_PY="
for %%P in (python.exe) do set "ORIGEN_PY=%%~$PATH:P"
"%ORIGEN_NODE%" "%~dp0Core\windows56\host-check.mjs" "%ORIGEN_PY%"
set "ORIGEN_RESULT=%ERRORLEVEL%"
echo.
pause
exit /b %ORIGEN_RESULT%
:missing
echo Node.js 22.13 or newer is required. Use a trusted local installation, then reopen CONNECT.
pause
exit /b 2
