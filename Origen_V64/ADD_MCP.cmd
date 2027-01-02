@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Origen MCP - Connections
call "%~dp0ORIGEN.cmd" mcp
exit /b %ERRORLEVEL%
