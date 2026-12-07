@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo РЕЖИМ РАЗРАБОТКИ: запускается только интерфейс без входа, PostgreSQL, MQTT и live-данных.
echo Для обычной работы используйте ЗАПУСТИТЬ_ПОЛНУЮ_СИСТЕМУ.bat
echo.

where npm >nul 2>&1
if errorlevel 1 (
  echo npm не найден. Сначала установите Node.js LTS.
  pause
  exit /b 1
)

if not exist node_modules (
  echo Первый запуск: устанавливаю зависимости интерфейса...
  call npm install
  if errorlevel 1 (
    echo Не удалось установить зависимости.
    pause
    exit /b 1
  )
)

start "" http://localhost:3000
npm run dev
pause
