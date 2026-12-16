#!/bin/bash
# Runs every test in order. A full run takes about 5 minutes.
cd "$(dirname "$0")"
PY=python3; [ -x ~/.venvs/phj/bin/python ] && PY=~/.venvs/phj/bin/python
set -e
$PY ui_translation.py
$PY ai_connect.py
$PY clip_analysis.py
$PY e2e.py zh travel 916 zh+en
$PY e2e.py en event 169 en+ms
$PY e2e_biz.py ms product 11 ms
$PY e2e_ai.py zh travel 916 zh
$PY e2e_reedit.py
$PY styles.py
$PY wide_layout.py
[ -d media/mixed ] || $PY make_mixed_media.py
$PY mixed_ratio.py
$PY photo_layout.py
$PY creation_modes.py
$PY stickers.py
$PY people_protect.py
$PY music_library.py
[ -f media/speech/times.json ] || $PY make_speech_media.py
$PY audio_mix.py
echo "ALL DONE — check output/ for screenshots and videos"
