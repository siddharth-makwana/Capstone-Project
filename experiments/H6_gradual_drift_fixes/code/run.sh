#!/bin/bash
# H6 grids (protocol.md). Reuses the H1 (PaySim) and H5 (IEEE-CIS) runners with identical seeds,
# writing to experiments/H6_gradual_drift_fixes/results/. Resumable.
set -u
cd "$(dirname "$0")/../../.."
PY=.venv-research/bin/python
OUT=experiments/H6_gradual_drift_fixes/results
LOG=experiments/pipeline.log
echo "$(date) H6 IEEE-CIS start" >> $LOG
$PY experiments/H5_ieee_cis_real_drift/code/run.py --triggers ANCH CUSUM-recall HYBRID-4 PERSIST \
    --out h6_ieee --res-dir $OUT --procs 5 2>&1 | grep --line-buffered -v n_jobs >> $LOG
echo "$(date) H6 PaySim start" >> $LOG
$PY experiments/H1_detector_comparison/code/run.py --detectors ANCH CUSUM-recall HYBRID-7 PERSIST \
    --out h6_paysim --procs 5 2>&1 | grep --line-buffered -v n_jobs >> $LOG
mv experiments/H1_detector_comparison/results/h6_paysim_* $OUT/ 2>/dev/null
echo "$(date) H6 done" >> $LOG
