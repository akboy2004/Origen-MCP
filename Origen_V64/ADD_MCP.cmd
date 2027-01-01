@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0ORIGEN.cmd" servers
exit /b %ERRORLEVEL%
