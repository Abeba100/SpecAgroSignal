@echo off
cd /d "%~dp0"

echo Starting SpecAgroSignal: Sensor + Local gateway + MQTT + Backend + PostgreSQL + Frontend...
docker compose up -d --build

if errorlevel 1 (
    echo.
    echo Failed to start the system.
    echo Make sure Docker Desktop is running.
    pause
    exit /b 1
)

echo.
echo App:      http://localhost:3000
echo API:      http://localhost:8000
echo API Docs: http://localhost:8000/docs
echo MQTT:     localhost:1883
echo Gateway:  http://localhost:8080/health
echo.
echo Pilot mode: simulator disabled. Start the DHT11 USB bridge separately.
echo Demo login: owner@specagro.local
echo Demo password: see DEFAULT_ADMIN_PASSWORD in .env
timeout /t 5 /nobreak >nul
start "" "http://localhost:3000"
pause
