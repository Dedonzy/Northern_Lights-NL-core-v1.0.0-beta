#!/bin/bash

echo ""
echo "======================================================================"
echo "🌟 Northern Lights Trading Engine - Dashboard Startup"
echo "   Advanced Order Block Trading with Market Structure Analysis"        
echo "======================================================================"
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "❌ Python is not installed"
        echo "Please install Python 3.8+ from https://python.org"
        exit 1
    else
        PYTHON_CMD="python"
    fi
else
    PYTHON_CMD="python3"
fi

echo "✅ Python found: $($PYTHON_CMD --version)"
echo ""

# Check if required files exist
if [ ! -f "streamlit_dashboard.py" ]; then
    echo "❌ streamlit_dashboard.py not found"
    echo "Please make sure all files are in the correct location"
    exit 1
fi

if [ ! -f "config/config.toml" ]; then
    echo "❌ config/config.toml not found"
    echo "Please make sure the config folder exists"
    exit 1
fi

echo "✅ Required files found"
echo ""

# Install dependencies if needed
echo "📦 Checking dependencies..."
if ! $PYTHON_CMD -c "import streamlit" &> /dev/null; then
    echo "📥 Installing dependencies..."
    $PYTHON_CMD -m pip install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "❌ Failed to install dependencies"
        exit 1
    fi
else
    echo "✅ Dependencies already installed"
fi

echo ""
echo "🚀 Starting Northern Lights Trading Dashboard..."
echo ""
echo "📊 Dashboard will open at: http://localhost:8520"
echo "🔧 Press Ctrl+C to stop the dashboard"
echo ""

# Start the dashboard
$PYTHON_CMD -m streamlit run streamlit_dashboard.py --server.port 8520 --server.headless false
