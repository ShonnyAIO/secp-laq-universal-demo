@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call INSTALAR_WINDOWS.bat
call .venv\Scripts\activate.bat
echo MODO RED LOCAL: asegure firewall, red confiable y ausencia de datos sensibles.
streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --browser.gatherUsageStats false
pause
