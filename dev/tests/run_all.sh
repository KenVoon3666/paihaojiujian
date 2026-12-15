#!/bin/bash
# Runs every test in order. A full run takes about 5 minutes.
cd "$(dirname "$0")"
set -e
python3 ui_translation.py
python3 ai_connect.py
python3 clip_analysis.py
python3 e2e.py zh travel 916 zh+en
python3 e2e.py en event 169 en+ms
python3 e2e_biz.py ms product 11 ms
python3 e2e_ai.py zh travel 916 zh
python3 e2e_reedit.py
python3 styles.py
python3 wide_layout.py
echo "ALL DONE — check output/ for screenshots and videos"
