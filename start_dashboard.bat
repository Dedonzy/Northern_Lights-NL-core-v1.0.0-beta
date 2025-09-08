@echo off
echo.
echo ======================================================================
echo 🌟 Northern Lights Trading Engine - Dashboard Startup
echo    Advanced Order Block Trading with Market Structure Analysis        
echo ======================================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python is not installed or not in PATH
    echo Please install Python 3.8+ from https://python.org
    pause
    exit /b 1
)

echo ✅ Python found
echo.

REM Check if required files exist
if not exist "streamlit_dashboard.py" (
    echo ❌ streamlit_dashboard.py not found
    echo Please make sure all files are in the correct location
    pause
    exit /b 1
)

if not exist "config\config.toml" (
    echo ❌ config\config.toml not found
    echo Please make sure the config folder exists
    pause
    exit /b 1
)

echo ✅ Required files found
echo.

REM Install dependencies if needed
echo 📦 Checking dependencies...
pip show streamlit >nul 2>&1
if errorlevel 1 (
    echo 📥 Installing dependencies...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo ❌ Failed to install dependencies
        pause
        exit /b 1
    )
) else (
    echo ✅ Dependencies already installed
)

echo.
echo 🚀 Starting Northern Lights Trading Dashboard...
echo.
echo 📊 Dashboard will open at: http://localhost:8520
echo 🔧 Press Ctrl+C to stop the dashboard
echo.

REM Start the dashboard
streamlit run streamlit_dashboard.py --server.port 8520 --server.headless false

pause
