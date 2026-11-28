#!/usr/bin/env bash
# One-take demo driver (see PLAN.md section 10). Run this in the terminal
# being recorded; --pace slows the agent down so each step is readable on
# camera, and the pauses keep the take timed to the caption track.
# Usage: bash demo/run_shots.sh
set -u
cd "$(dirname "$0")/.."
pause() { echo; echo "--- $1 ---"; sleep "${2:-4}"; }
rm -f STOP
pause "SHOT 1: full unattended demo run" 2
python3 -m src.main --demo --pace 3
pause "SHOT 2: the digest" 3
cat "$(ls -t outputs/digests/*.md | head -1)"
sleep 6
pause "SHOT 3: second run - a STOP file appears mid-run" 3
( sleep 7; touch STOP ) &
python3 -m src.main --demo --pace 3; echo "exit code: $?"
rm -f STOP
pause "SHOT 4: the trace, highlights only (fetch -> screen -> score -> pick -> end)" 3
python3 demo/trace_highlights.py "$(ls -t traces/*.jsonl | head -1)"
pause "done" 2
