@echo off
cd /d "%~dp0"
echo Starting the real DHT11 sensor bridge on COM3...
echo Arduino Serial Monitor must be closed.
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\serial_dht11_bridge.ps1" -PortName COM3
echo.
echo The sensor bridge has stopped.
pause
