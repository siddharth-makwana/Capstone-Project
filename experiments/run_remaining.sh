#!/bin/bash
# Runs the remaining pre-registered grids: H7 (multi-window retraining), H3 (label delay), H1b (small windows).
# Each grid is resumable; re-run this script to continue after a stop.
set -u
cd "$(dirname "$0")/.."
PY=.venv-research/bin/python
LOG=experiments/pipeline.log
echo "$(date) H7 multi-window retraining start" >> $LOG
$PY experiments/H7_multiwindow_retraining/code/run.py --procs 5 2>&1 | grep --line-buffered -v n_jobs >> $LOG
echo "$(date) H7 done" >> $LOG
echo "$(date) H3 label delay start" >> $LOG
$PY experiments/H1_detector_comparison/code/run.py --out h3 --label-delay 1 2 3 --magnitudes 0 100 200 \
  --detectors OURS DDM-fraud ADWIN-fraud STEPD-fraud DDM KS-scores Periodic-1 Periodic-3 Static \
  --procs 5 2>&1 | grep --line-buffered -v n_jobs >> $LOG
echo "$(date) H3 done" >> $LOG
echo "$(date) H1b small-window start" >> $LOG
$PY experiments/H1b_small_windows/code/run.py --procs 5 2>&1 | grep --line-buffered -v n_jobs >> $LOG
echo "$(date) H1b done — H7+H3+H1b COMPLETE" >> $LOG
