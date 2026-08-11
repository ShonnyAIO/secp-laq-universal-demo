#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || ./INSTALAR_MAC_LINUX.sh
. .venv/bin/activate
streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
