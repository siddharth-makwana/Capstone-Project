# H3 — Label delay on PaySim (CONFIRMATORY protocol, locked before running)

## Question
How much do detection delay and post-drift recall degrade when fraud labels arrive d windows
(days) late, for label-based triggers vs the label-free KS trigger and periodic schedules?

## Setup
Identical to H1 (same seeds, onsets, patterns, bootstrap) with label_delay d ∈ {1, 2, 3}.
Triggers: OURS, DDM-fraud, ADWIN-fraud, STEPD-fraud, DDM, KS-scores, Periodic-1, Periodic-3, Static.
Magnitudes {0, 100, 200}. Under delay, retraining uses the newest *labelled* window (w−d), which
for d ≥ 1 may predate the onset — the loop is allowed to retrain on stale data, as in production.

## Metrics
Detection delay measured from onset to the alarm (alarm at window w uses labels of w−d, so
delay ≥ d by construction); mean post-onset recall; #retrains; false alarms.

## Predictions
1. Detection delay of label-based triggers ≈ d + (H1 delay).
2. Post-onset recall of OURS falls roughly linearly with d (≈ one lost window of recovery per day of delay).
3. Periodic-1 loses the same windows (it also needs labels to retrain) → gap between OURS and
   Periodic-1 stays about constant; OURS keeps its retrain-count advantage.
