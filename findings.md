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

## Update 2026-11-17 (cycle 2 — after H2 and H5)
- **Drift type decides the best trigger.** On IEEE-CIS (real, gradual drift) the gated trigger fires
  1.4× in 18 weeks: +0.008 AUC-PR over static (p=0.002) vs +0.045 for weekly retraining (p<1e-4 gap).
  It has the best gain per retrain (0.006 vs 0.0025), but the 10pp gate is too conservative for gradual
  erosion. Sensitive STEPD-fraud gets +0.024. Recommendation: gated trigger + periodic floor.
- **Overall-error false-alarm storms were PaySim-specific** (volume collapse): on IEEE-CIS DDM/ADWIN fire 1–3×.
- **Label delay erodes everything**: 2-week delay keeps ~25% of weekly retraining's gain, ~35% of ours.
- **PaySim AUC-PR is 60% simulator timing artifact** (H2: −hour_of_day 0.462 → 0.185).
- Retraining at a frozen threshold trades precision for recall (oversampling shifts scores) → AUC-PR primary,
  recalibrate threshold after retrain.
- H1b smoke test: 6 h windows → 15 false alarms/no-drift run (diurnal recall cycle), pending full grid.

## Update 2026-11-17 (cycle 3 — after H6)
- **H6 refuted: none of the four gradual-drift fixes passes.** Anchored reference and CUSUM keep PaySim
  perfect but lift IEEE-CIS gain only to +0.0105 (vs +0.0084, n.s.); target was +0.0225.
- **Under gradual drift, how often you retrain dominates when.** IEEE gain tracks retrain count across all
  triggers; smart triggers are only modestly more efficient per retrain than a schedule.
- **Post-retrain blind spot**: a retrain resets the gate's reference; drift starting in the next 2 windows is
  invisible. HYBRID-7 missed 12/12 drifts that began 1–2 days after a scheduled retrain, 0/18 otherwise.
- Next lever: what each retrain learns (e.g. last N labelled windows), not trigger timing.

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

## Update 2026-11-22 (cycle 4 — after H7)
- **H7 passes at N = all**: retraining OURS on every labelled window (not just the newest) lifts IEEE-CIS gain
  +0.008 → +0.026 at ~2 retrains (beats Periodic-4 N=1, +0.018 at 4 retrains, p = 0.001) and keeps PaySim within
  the bar (recall 0.825 vs 0.822 — thin).
- Retrain content matters as much as timing; but weekly retraining improves too (+0.068), so frequency still wins.
- Larger N lowers recall at the frozen threshold (calibration shift) while AUC-PR rises → re-calibrate threshold.
- **H3 (PaySim label delay) confirmed**: abrupt-drift recall falls ~0.04 per day of delay for every trigger; ranking
  unchanged; OURS ≈ daily retraining at every d with 1 retrain. Label-free KS gains nothing (retrain needs labels).
- **H1b (small windows)**: windows must span the daily cycle. Sub-daily windows make every recall trigger fire on
  time-of-day recall swings (OURS 15–19 FA/stream); the z-test only matters at ~20 positives/window.
  Candidate follow-up: seasonally matched reference (same hours of previous days).
- **H8 (3-day retraining, IEEE-CIS) confirmed**: retraining every 3 days beats ~weekly (+0.012 AUC-PR, p<0.001)
  but with diminishing returns (1.39x the gain for 2x the retrains), and only with fresh labels: at 6 days of label
  delay the edge is +0.002, at 15 days it reverses (N=1). Training on every labelled window (+0.035) is a larger
  lever than retraining more often.
- **H9 (the full recipe, 360 runs)**: gated trigger + floor that keeps the reference + all labelled windows passes the
  locked bars on both drift types (IEEE +0.0349 at 4.2 retrains; PaySim miss 0.033, recall 0.829). It ties the best
  simple strategy in each regime (Periodic-4 on gradual, OURS on abrupt) and no single simple strategy does both;
  keeping the reference removes the blind spot (13 → 1 misses of 30). The fixed alert budget is a capacity control:
  −0.016 recall at equal AUC-PR, and it cannot be used when attacks raise fraud volume. Retrains pay off against
  Periodic-1 only above R ≈ 3,300 per retrain (100 per missed fraud).
