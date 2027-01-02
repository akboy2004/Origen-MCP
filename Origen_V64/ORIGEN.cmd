@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "NODE_OPTIONS="
set "NODE_PATH="
set "ORIGEN_NODE=%ProgramFiles%\nodejs\node.exe"
if not exist "%ORIGEN_NODE%" for %%N in (node.exe) do set "ORIGEN_NODE=%%~$PATH:N"
if not defined ORIGEN_NODE goto missing
if not exist "%ORIGEN_NODE%" goto missing
set "MODE=start"
if "%~1"=="" goto run
for %%M in (start mcp servers upgrade connect claude chat ai studio cloudflare setup-cloud enroll export) do if /I "%~1"=="%%M" (
 set "MODE=%%M"
 goto run
)
echo Use mcp, servers, upgrade, connect, claude, chat, ai, studio, cloudflare, setup-cloud, enroll, export or start.
exit /b 2
:run
"%ORIGEN_NODE%" "%~dp0origen.mjs" %MODE%
set "ORIGEN_RESULT=%ERRORLEVEL%"
if not "%ORIGEN_RESULT%"=="0" pause
exit /b %ORIGEN_RESULT%
:missing
echo Install Node.js 24 LTS using SETUP.cmd, then reopen ORIGEN.cmd.
pause
exit /b 2
