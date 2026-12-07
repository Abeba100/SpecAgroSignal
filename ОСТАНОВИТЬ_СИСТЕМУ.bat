@echo off
cd /d "%~dp0"
echo Stopping SpecAgroSignal...
docker compose down
echo Done. PostgreSQL and MQTT data remain saved in Docker volumes.
pause
