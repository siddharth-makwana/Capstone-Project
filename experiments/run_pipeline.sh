#!/bin/bash
# Runs the remaining pre-registered experiments one after another once H1 has finished.
# Usage (from project root): bash experiments/run_pipeline.sh
set -u
cd "$(dirname "$0")/.."
PY=.venv-research/bin/python
LOG=experiments/pipeline.log

while pgrep -f "H1_detector_comparison/code/run.py" >/dev/null; do sleep 60; done
echo "$(date) H1 finished" >> $LOG

echo "$(date) H2 ablation start" >> $LOG
$PY experiments/H2_artifact_ablation/code/run.py --train --n-jobs 8 >> $LOG 2>&1
echo "$(date) H2 done (exit $?)" >> $LOG

echo "$(date) H5 IEEE-CIS start" >> $LOG
$PY experiments/H5_ieee_cis_real_drift/code/run.py --procs 5 2>&1 | grep -v n_jobs >> $LOG
echo "$(date) H5 done" >> $LOG

echo "$(date) H3 label delay start" >> $LOG
$PY experiments/H1_detector_comparison/code/run.py --out h3 --label-delay 1 2 3 --magnitudes 0 100 200 \
  --detectors OURS DDM-fraud ADWIN-fraud STEPD-fraud DDM KS-scores Periodic-1 Periodic-3 Static \
  --procs 5 2>&1 | grep -v n_jobs >> $LOG
echo "$(date) H3 done — PIPELINE COMPLETE" >> $LOG
