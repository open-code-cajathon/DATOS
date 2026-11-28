@echo off
setlocal
cd /d "%~dp0"
python -c "import streamlit, pandas, sklearn, plotly" 2>nul
if errorlevel 1 (
  echo Instalando dependencias de XSpectra-e...
  python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo No se pudieron instalar dependencias. Revisa la conexion e intenta otra vez.
    pause
    exit /b 1
  )
)
start "" http://localhost:8504
python -m streamlit run app.py --server.port 8504

