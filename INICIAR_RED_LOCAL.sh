#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || ./INSTALAR_MAC_LINUX.sh
. .venv/bin/activate
echo "MODO RED LOCAL: use solo en red confiable y con datos demo."
streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --browser.gatherUsageStats false
