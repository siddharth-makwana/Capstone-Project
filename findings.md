# Findings — DriftSentry

## Research question
Is a window-level, effect-size-gated two-proportion test on fraud recall a better retraining
trigger for fraud streams than standard performance-aware detectors and periodic schedules,
and how do detection and recovery degrade under realistic label delay?

## Current understanding (2026-11-17, cycle 1 — after H1)
- **What to monitor matters more than how to test it.** On PaySim with injected new-fraud drift
  (720 runs, 18 triggers, 10 seeds), every *fraud-class* trigger (ours, HDDM_A-fraud, DDM-fraud,
  ADWIN-fraud, STEPD-fraud) dominates every *overall-error* detector (DDM, EDDM, ADWIN, PH, HDDM):
  0–2.5 vs 1–14 false alarms per 17-day no-drift stream, and 1–3.6 vs 2–15 retrains per run.
- **The gated recall test is in the top group, tied, not uniquely best.** OURS: 0 false alarms
  (0/10 no-drift runs), detection in the onset window (delay 0), 1 miss in 30 (at the smallest drift),
  post-onset recall 0.832 with 0.97 retrains. HDDM_A-fraud is statistically indistinguishable
  (recall 0.834, 0 FA, delay 0.17). Friedman/Nemenyi: top 7 triggers are all within the CD.
- **Daily retraining buys nothing measurable**: Periodic-1 recall 0.836 vs OURS 0.832 (p=0.12)
  at 17.5× the retraining cost. Weekly retraining (Periodic-7) misses 60% of drifts in time.
- **The effect-size gate, not the significance test, prevents false alarms at daily windows.**
  DROP-only (≥10pp rule) = OURS in all 40 scenarios; z-test alone fires in 6/10 no-drift runs.
  The z-test should only matter with few fraud cases per window (untested: H1b).
- **Replay prevents forgetting (H4 supported)**: original-fraud recall after retraining 0.82 vs
  0.814 static.
- PaySim is a poor *drift* testbed by itself: fraud ~265±23/day at a constant rate while legit volume
  ranges 0–574k/day. This volume/prior shift is what overall-error and label-free score detectors
  mistake for drift (KS-on-scores fires at every opportunity).
- PaySim feature audit: hour_of_day (AUC 0.68; 28.7% vs 1.8% of txns at 0–6h) is an injection-timing
  artifact; dest_* is partly artifact; sender-history features carry no signal (AUC 0.50).

## Patterns and insights
- Mechanism for the overall-error failure: at 4–60% precision, the error stream is mostly false
  positives whose count scales with legit volume; volume collapses after day 16, so the error *rate*
  jumps — a p(y)/p(x) shift, not a p(y|x) shift. Class-conditional monitoring is invariant to it.
- Effect-size gating is what makes a statistical test usable on large windows: with hundreds of
  fraud cases, a 3–5pp recall wobble is "significant" but operationally irrelevant.

## Lessons and constraints
- Always bootstrap windows across seeds; single-run results (v1) are not evidence.
- Append-mode CSVs need one fixed schema per row (bug hit and fixed 2026-11-17).
- Retrain cost: PaySim RF 300 trees ~1–3 s; Periodic-1 runs dominate grid time (17 retrains + re-scoring
  400k-row days). IEEE-CIS uses 100 trees for tractability.
- Same retrain function for all triggers, so only the trigger differs.
- macOS grep (ugrep) rejects ERE back-references — keep monitor filters simple.

## Open questions
- H1b: at what fraud-count per window does the z-test start to matter vs the drop gate? (smaller windows)
- H5: does the ranking hold on IEEE-CIS real drift (no injected onset)?
- H3: how much does label delay (1–3 days) cost each trigger?
- H2: how much of PaySim's absolute performance comes from the hour/dest artifacts?
