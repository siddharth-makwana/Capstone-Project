# H1 — Detector comparison (CONFIRMATORY protocol, locked before running)

## Question
Does DriftSentry's window-level two-proportion z-test on fraud recall, gated by a minimum
drop (z >= 2.33 AND drop >= 0.10), produce fewer false alarms than standard detectors while
detecting injected fraud drift at least as quickly?

## Setup
- Stream: real PaySim held-out period (last 20%, days 14–30), one window per day.
- Base model: `model_v5_honest.pkl` (RF, threshold 0.7). Same retrain function for every
  strategy (replay buffer + new window, new fraud x5, RF 300 trees, leaf 20), so only the
  *trigger* differs.
- Drift: one new fraud pattern injected from onset day `o ~ U{18..24}` with magnitude
  `m ∈ {50, 100, 200}` fraud/day; pattern parameters (amount, fan-in, hour ranges) jittered
  per seed around the two scam families in `scam_patterns.py`.
- No-drift runs: each window bootstrap-resampled (with replacement) per seed to estimate the
  false-alarm rate under sampling noise.
- Seeds: 10 per (scenario × magnitude).

## Detectors (trigger -> retrain, detector reset after retrain)
- OURS: gated z-test (z>=2.33, drop>=0.10), ref = last 3 windows of current model.
- OURS-z-only (no drop gate), DROP-only (fixed 10pp rule, the original project plan).
- Overall-error streams (river 0.21): DDM, EDDM, ADWIN, Page-Hinkley, HDDM_A, HDDM_W, KSWIN.
- Fraud-class streams (error = missed fraud, fraud rows only): DDM-fraud (DDM-OCI-style),
  ADWIN-fraud, STEPD-fraud (recent 30 vs overall, alpha 0.003).
- Schedules: static (never), periodic every 1 / 3 / 7 windows.

## Metrics
False alarms (alarms before onset, and all alarms in no-drift runs), detection delay
(windows from onset to first alarm), miss (no alarm within 4 windows of onset), mean recall
and precision over post-onset windows, number of retrains.

## Predictions
1. Overall-error detectors miss or lag: injected misses are <1% of window volume and the
   error stream is dominated by false positives and PaySim's volume/prior shift.
2. Fraud-class streaming detectors detect fast but raise more false alarms than OURS.
3. OURS: ~0 false alarms, delay 0–1 window at m>=100; may miss at m=50.
4. Periodic-every-window matches OURS on recall but needs ~3–5x more retrains.
