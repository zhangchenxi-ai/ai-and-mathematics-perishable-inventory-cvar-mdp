@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=python"
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
"%PY%" -m agent.graph_agent --no-llm --demo
echo.
pause
