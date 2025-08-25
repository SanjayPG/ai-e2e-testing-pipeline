@echo off
setlocal enabledelayedexpansion

echo ========================================
echo E2E Testing Pipeline Application Starter
echo ========================================
echo.

REM Check if Python is available
echo [1/6] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8+ and try again
    pause
    exit /b 1
) else (
    for /f "tokens=2" %%i in ('python --version 2^>^&1') do echo Found Python %%i
)

REM Check if Node.js is available
echo [2/6] Checking Node.js installation...
node --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js is not installed or not in PATH
    echo Please install Node.js 16+ and try again
    pause
    exit /b 1
) else (
    for /f %%i in ('node --version') do echo Found Node.js %%i
)

REM Check if frontend directory exists
echo [3/6] Checking project structure...
if not exist "frontend" (
    echo ERROR: Frontend directory not found
    echo Make sure you're running this from the project root directory
    pause
    exit /b 1
)
if not exist "src" (
    echo ERROR: Backend src directory not found
    echo Make sure you're running this from the project root directory
    pause
    exit /b 1
)
echo Project structure OK

REM Check and install Python dependencies
echo [4/6] Checking Python dependencies...
if exist "requirements.txt" (
    echo Installing/updating Python dependencies...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo WARNING: Some Python dependencies may not have installed correctly
    )
) else (
    echo WARNING: requirements.txt not found
)

REM Check and install Node.js dependencies
echo [5/6] Checking Node.js dependencies...
if exist "frontend\package.json" (
    if not exist "frontend\node_modules" (
        echo Installing Node.js dependencies...
        cd frontend
        npm install
        if errorlevel 1 (
            echo ERROR: Failed to install Node.js dependencies
            cd ..
            pause
            exit /b 1
        )
        cd ..
    ) else (
        echo Node.js dependencies already installed
    )
) else (
    echo ERROR: frontend/package.json not found
    pause
    exit /b 1
)

REM Start the servers
echo [6/6] Starting servers...
echo.

echo Starting Backend Server (FastAPI)...
start "E2E Pipeline Backend" cmd /k "echo Backend Server Starting... && python -m uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000"

echo Waiting for backend to initialize...
timeout /t 5 /nobreak >nul

echo Starting Frontend Development Server (React)...
start "E2E Pipeline Frontend" cmd /k "echo Frontend Server Starting... && cd frontend && npm start"

echo.
echo ========================================
echo Application is starting up!
echo ========================================
echo.
echo Backend API: http://localhost:8000
echo Frontend UI: http://localhost:3000
echo API Docs: http://localhost:8000/docs
echo.
echo Both servers are running in separate windows.
echo Close those windows to stop the servers.
echo.
echo Press any key to close this launcher...
pause >nul