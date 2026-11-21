# H7 — Analysis: multi-window retraining (450 runs, completed 2026-11-22)

90 IEEE-CIS runs (OURS / Periodic-4 / Periodic-1 × N ∈ {2, 4, all} × 5 seeds × d ∈ {0, 2}) + 360 PaySim runs
(OURS / Periodic-7 / Periodic-1 × N ∈ {2, 4, all} × the 40 H1 scenarios). N = 1 rows are the H5 / H1 runs
(same seeds, same code path). No duplicate keys. Gain = AUC-PR − static AUC-PR, mean over weeks.

## Verdict against the locked pass criterion: PASSES at N = all (not at N = 2 or 4)

| OURS, N | IEEE gain d=0 (≥0.0225) | IEEE retrains (≤6) | PaySim FA/no-drift (≤0.5) | delay (≤0.5) | miss (≤0.05) | recall (≥0.822) | Result |
|---|---|---|---|---|---|---|---|
| 1 (H5/H1) | +0.0084 ✗ | 1.4 ✓ | 0.0 ✓ | 0.0 ✓ | 0.033 ✓ | 0.832 ✓ | FAIL |
| 2 | +0.0143 ✗ | 1.8 ✓ | 0.0 ✓ | 0.0 ✓ | 0.033 ✓ | 0.832 ✓ | FAIL |
| 4 | +0.0191 ✗ | 1.4 ✓ | 0.0 ✓ | 0.0 ✓ | 0.033 ✓ | 0.829 ✓ | FAIL |
| **all** | **+0.0255 ✓** | **2.0 ✓** | **0.0 ✓** | **0.0 ✓** | **0.033 ✓** | **0.825 ✓** | **PASS** |

The PaySim recall margin is thin (0.825 vs bar 0.822).

### IEEE-CIS gain by N (mean over 5 seeds; sd ≈ 0.001–0.003)
| Trigger | retrains | N=1 | N=2 | N=4 | N=all | d=2: N=1 → all |
|---|---|---|---|---|---|---|
| OURS | 1.4–2.0 | +0.0084 | +0.0143 | +0.0191 | +0.0255 | +0.0029 → +0.0133 |
| Periodic-4 | 4 | +0.0178 | +0.0237 | +0.0306 | +0.0341 | +0.0083 → +0.0188 |
| Periodic-1 | 18 | +0.0450 | +0.0552 | +0.0651 | +0.0676 | +0.0114 → +0.0265 |

Paired (d = 0, 5 seeds): OURS N=all vs OURS N=1 +0.017 (p < 0.001); vs Periodic-4 N=1 +0.0077 with half the
retrains (p = 0.001); vs Periodic-1 N=1 −0.019 (p < 0.001). Every N > 1 beats N = 1 for OURS at d = 0 and d = 2
(all p ≤ 0.03).

## Predictions vs outcome (CONFIRMATORY)
1. Gain per retrain rises with N for every trigger — MOSTLY CONFIRMED: monotone for both schedules; for OURS
   N=4 (0.0136/retrain) ≈ N=all (0.0127), because OURS retrained 1.4× vs 2.0× (the N changes the model, which
   changes later alarms).
2. OURS N = 4 or all reaches +0.015 to +0.025 — CONFIRMED (+0.019, +0.0255; the latter just above the range).
3. Periodic-1 gains little from larger N — REFUTED. It gains +0.023, *more* than OURS in absolute terms. Older
   windows are not redundant for a weekly retrainer: on IEEE-CIS a bigger recent sample helps everyone.
4. PaySim: larger N slightly lowers recall on the new pattern; OURS passes at N=2, 4, may fail at all —
   PARTLY CONFIRMED: recall on injected fraud falls 0.847 → 0.824 at N = all, but OURS still passes. Delay,
   misses and false alarms are unchanged for every N (N changes what is learned, not when the trigger fires).

## What we learned
1. **Retrain content matters as much as retrain timing.** With the same trigger, using every labelled window
   triples OURS's IEEE-CIS gain (+0.008 → +0.026) at ~2 retrains, beating a 4-weekly schedule that retrains
   twice as often. This answers the H6 pivot: the gradual-drift gap is mostly a data problem, not a detector
   problem.
2. **It does not close the gap to weekly retraining.** Periodic-1 also improves, so the ranking by retrain
   count stays; frequency still buys gain under gradual drift (H6 conclusion stands, shifted up).
3. **Label delay still erodes everything** (d = 2 halves every gain), but N = all recovers much of it for OURS
   (+0.0029 → +0.0133).
4. **Caveat — recall at the frozen threshold falls with N on IEEE-CIS** (OURS 0.621 → 0.579; same pattern for
   all triggers) while AUC-PR rises. A larger, more balanced retraining set shifts score calibration, so the
   frozen threshold 0.4752 becomes stricter. Ranking quality improves; operating-point recall does not. A
   deployment would need threshold re-calibration on each retrain (not tested; exploratory follow-up).
5. **Small dilution on abrupt drift**: on PaySim, N = all costs 0.007 recall and 0.026 AUC-PR for OURS, mostly
   on transfer-ring patterns (0.830 → 0.821). N = 4 is the safer compromise if PaySim-style abrupt drift
   dominates; N = all if gradual drift dominates.

## Caveats
- IEEE-CIS informed this hypothesis (as in H6); it is not an untouched test set. N was fixed a priori; all
  N are reported.
- 5 IEEE seeds are bootstrap resamples of one real stream, so seed variance understates real-world variance.
- The pass is narrow on PaySim recall (0.003 above the bar).
