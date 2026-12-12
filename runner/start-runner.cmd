@echo off
rem Lance l executant du studio LOUK dans cette fenetre (Ctrl+C pour l arreter).
cd /d "%~dp0"
where uv >nul 2>nul
if %errorlevel%==0 (uv run --no-project --python 3.12 runner.py %*) else (python runner.py %*)
