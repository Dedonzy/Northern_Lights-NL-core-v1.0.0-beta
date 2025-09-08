@echo off
echo Starting Northern Lights Trading Dashboard...
python -m streamlit run streamlit_dashboard.py --server.port 8501 --server.headless true
pause
