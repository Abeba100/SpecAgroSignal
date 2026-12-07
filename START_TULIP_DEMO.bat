@echo off
cd /d "%~dp0"
pwsh -NoProfile -File tools\prepare-demo.ps1
if errorlevel 1 exit /b 1
docker compose --env-file .env.demo -f compose.demo.yml up -d --build
if errorlevel 1 exit /b 1
start http://localhost:3001
