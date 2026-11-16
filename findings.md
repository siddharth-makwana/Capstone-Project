# Findings — DriftSentry

## Research question
Is a window-level, effect-size-gated two-proportion test on fraud recall a better retraining
trigger for fraud streams than standard performance-aware detectors and periodic schedules,
and how do detection and recovery degrade under realistic label delay?

## Current understanding (2026-11-16, cycle 0)
- v1 paper's mechanism reproduces in the new harness (w20 recall 0.487 → 0.89 after retrain).
- PaySim is a poor *drift* testbed by itself: fraud is ~265±23/day at constant rate, while legit
  volume ranges 0–574k/day. This prior/volume shift is not concept drift but it moves every
  window-level score distribution, so label-free score monitors fire constantly (KS on scores
  fired at every opportunity in the smoke test).
- PaySim feature audit: hour_of_day (AUC 0.68; 28.7% vs 1.8% of txns at 0–6h) is an injection-
  timing artifact; dest_* (TRANSFER to once-seen recipient 54.5% vs 1.5%) is partly artifact;
  sender-history features are useless (AUC 0.50) because senders almost never repeat.

## Patterns and insights
(pending H1/H5)

## Lessons and constraints
- Always score windows with bootstrap resampling across seeds; single-run results (v1) are not evidence.
- Overall-error detectors on PaySim are dominated by false positives (precision 4–60% per window).
- Retrain cost: ~1–3 s (PaySim RF 300 trees, ~125k rows); IEEE-CIS uses 100 trees for tractability.
- Keep the same retrain function across triggers so only the trigger differs.

## Open questions
- Does the drop gate (≥10pp) buy anything beyond the z-test alone? (H1 OURS vs OURS-z-only)
- Does the advantage survive real drift (H5) and label delay (H3)?
- Forgetting: does replay keep recall on original fraud (H4, measured inside H1 via recall_real)?
