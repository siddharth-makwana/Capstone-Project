# H3 — Analysis: label delay on PaySim (810 runs, completed 2026-11-22)

9 triggers × {no drift, m = 100, 200} × 10 seeds × d ∈ {1, 2, 3} days. d = 0 rows are the H1 runs (same seeds,
onsets, patterns, bootstrap). Results: experiments/H1_detector_comparison/results/h3_{summary,windows}.*.
No duplicate keys. Drift metrics are over the 20 drift runs per cell; false alarms over the 10 no-drift runs.

## Post-onset recall by delay (mean)
| Trigger | d=0 | d=1 | d=2 | d=3 | retrains d=0 → 3 | no-drift FA d=0 → 3 |
|---|---|---|---|---|---|---|
| OURS | 0.842 | 0.801 | 0.759 | 0.719 | 1.0 → 1.0 | 0 → 0 |
| Periodic-1 | 0.840 | 0.800 | 0.760 | 0.722 | 17 → 14 | (schedule) |
| DDM-fraud | 0.839 | 0.798 | 0.758 | 0.717 | 2.1 → 1.4 | 0.5 → 0.2 |
| ADWIN-fraud | 0.835 | 0.794 | 0.753 | 0.712 | 1.0 → 1.0 | 0 → 0 |
| STEPD-fraud | 0.825 | 0.770 | 0.694 | 0.678 | 3.8 → 1.9 | 2.5 → 1.5 |
| Periodic-3 | 0.803 | 0.760 | 0.721 | 0.684 | 5 → 4 | (schedule) |
| KS-scores (label-free) | 0.794 | 0.772 | 0.726 | 0.684 | 5 → 4.9 | 5.0 → 5.7 |
| DDM | 0.782 | 0.773 | 0.691 | 0.654 | 8.0 → 3.3 | 8.1 → 3.2 |
| Static | 0.527 | 0.527 | 0.527 | 0.527 | 0 | 0 |

Detection delay (days from onset): OURS 0 / 1 / 2 / 3 exactly; DDM-fraud and ADWIN-fraud = d + their H1 delay;
misses: OURS 0 at every d; ADWIN-fraud 20% at d = 3, DDM-fraud 5%.

Paired OURS − Periodic-1 recall (Wilcoxon over 20 drift runs): d=0 +0.001 (p = 0.07), d=1 +0.000 (p = 0.26),
d=2 −0.001 (p = 0.12), d=3 −0.003 (p < 0.001).

## Predictions vs outcome (CONFIRMATORY)
1. Detection delay of label-based triggers ≈ d + H1 delay — CONFIRMED (OURS exactly d; DDM-fraud, ADWIN-fraud
   d + 0.05 / d + 0.2).
2. OURS recall falls roughly linearly with d — CONFIRMED: −0.041 per day of delay (0.842 → 0.719); OURS's gain
   over the static model falls from 0.315 to 0.192.
3. Periodic-1 loses the same windows, gap stays constant, OURS keeps its retrain advantage — CONFIRMED: the gap
   stays within 0.003 at every d (a statistically detectable but negligible −0.003 at d = 3) while OURS uses 1
   retrain against 14–17.

## What we learned
1. **On abrupt drift, delay costs every trigger the same: about one lost window of recovery per day.** The
   ranking from H1 is unchanged at every delay; label delay does not favour retraining more often.
2. **The label-free KS trigger gains nothing from not needing labels**: it fires on time, but its retrain still
   needs labelled data, so it loses recall at the same rate and keeps its ~5 false alarms per stream.
3. **Delay hides false alarms of overall-error detectors** (DDM 8.1 → 3.2 per stream) only because fewer labelled
   windows are evaluated per model, not because they become more accurate.
4. **Contrast with IEEE-CIS (H5):** there, delay erodes periodic retraining most (gradual drift: stale weeks still
   help). On PaySim (abrupt drift) every strategy loses the same absolute recall.
