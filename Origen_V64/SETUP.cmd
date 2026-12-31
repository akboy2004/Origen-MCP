@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "NODE_PATH="
set "NODE_OPTIONS="
set "ORIGEN_NODE=%ProgramFiles%\nodejs\node.exe"
if not exist "%ORIGEN_NODE%" for %%N in (node.exe) do set "ORIGEN_NODE=%%~$PATH:N"
if not defined ORIGEN_NODE goto install
if not exist "%ORIGEN_NODE%" goto install
"%ORIGEN_NODE%" -e "process.exit(Number(process.versions.node.split('.')[0])>=24?0:1)"
if not errorlevel 1 goto connect
echo Node.js 24 LTS or newer recommended. Review existing projects before upgrading.
:install
echo Origen MCP V64 setup. Requires Node.js. No AI login or editor installation.
echo WinGet can install or update OpenJS.NodeJS.LTS. Review the publisher and OS prompts.
set "ORIGEN_WINGET=%LOCALAPPDATA%\Microsoft\WindowsApps\winget.exe"
if not exist "%ORIGEN_WINGET%" goto manual
choice /C YN /N /M "Install Node.js LTS via WinGet [Y/N]? "
if errorlevel 2 exit /b 0
if not errorlevel 1 exit /b 1
"%ORIGEN_WINGET%" install --exact --id OpenJS.NodeJS.LTS --source winget --interactive
if errorlevel 1 goto manual
echo Reopen SETUP.cmd in a new window when installation finishes.
pause
exit /b 0
:manual
echo Install a supported official Node.js LTS from https://nodejs.org/ and reopen SETUP.cmd.
pause
exit /b 2
:connect
choice /C OGC /M "O Origen (chat and tools), G ChatGPT Studio, C Codex registration"
if errorlevel 4 exit /b 2
if errorlevel 3 goto codex
if errorlevel 2 goto chat
if not errorlevel 1 exit /b 2
call "%~dp0ORIGEN.cmd"
exit /b %ERRORLEVEL%
:chat
call "%~dp0CHATGPT.cmd"
exit /b %ERRORLEVEL%
:codex
call "%~dp0CONNECT.cmd"
exit /b %ERRORLEVEL%
