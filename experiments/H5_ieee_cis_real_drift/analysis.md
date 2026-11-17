# H5 — Analysis: IEEE-CIS real drift (195 runs, completed 2026-11-17)

13 triggers × 5 bootstrap seeds × label delay d ∈ {0, 1, 2} weeks; 18 weekly windows (weeks 8–25).
Files: results/h5_summary.csv, h5_weeks.csv.gz, h5_table.csv, h5_tests.csv, h5_static_trend.txt;
figure paper/v2/figures/ieee_weekly_and_delay.pdf. Tests: paired t-test over 5 seeds (Wilcoxon
cannot go below p = 0.0625 with n = 5; reported alongside).

## Main results (d = 0; mean over 5 seeds)

| Trigger | AUC-PR | gain vs static | retrains | gain / retrain | recall | precision |
|---|---|---|---|---|---|---|
| Periodic-1 (weekly) | **0.513** | **+0.045** | 18 | 0.0025 | 0.676 | 0.257 |
| Periodic-2 | 0.500 | +0.032 | 9 | 0.0035 | 0.659 | 0.258 |
| STEPD-fraud | 0.492 | +0.024 | 6.8 | 0.0035 | 0.649 | 0.262 |
| Periodic-4 | 0.486 | +0.018 | 4 | 0.0044 | 0.639 | 0.265 |
| KS-scores | 0.483 | +0.015 | 4 | 0.0037 | 0.625 | 0.271 |
| ADWIN-fraud / DDM-fraud | 0.479 | +0.012 / +0.011 | 2.0 / 2.6 | 0.006 / 0.004 | 0.62 | 0.27–0.28 |
| ADWIN / DDM (overall error) | 0.478 / 0.476 | +0.011 / +0.008 | 2.8 / 1.2 | 0.004 / 0.007 | 0.60 / 0.58 | 0.29 / 0.31 |
| **OURS** (= DROP-only) | 0.476 | +0.008 | **1.4** | **0.0060** | 0.621 | 0.272 |
| Static | 0.468 | 0 | 0 | — | 0.511 | 0.364 |

Paired tests (d = 0): OURS > Static +0.008 (p = 0.002, 5/5 seeds); Periodic-1 > OURS +0.037 (p < 1e-4);
Periodic-4 > OURS +0.009 (p = 0.002); STEPD-fraud > OURS +0.016 (p = 0.009); OURS vs DDM / ADWIN n.s.

Label delay — gain over static (d = 0 → 1 → 2 weeks):
Periodic-1 +0.045 → +0.021 → +0.011; STEPD-fraud +0.024 → +0.010 → +0.006; OURS +0.008 → +0.005 → +0.003.
Periodic-1 − OURS: +0.037 → +0.016 → +0.009 (all p < 0.001).

Static drift: weekly AUC-PR slope −0.0051/week (p = 0.078); first 4 weeks 0.522 vs last 4 weeks 0.455.

## Predictions vs outcome (CONFIRMATORY)
1. "Static model degrades (negative AUC-PR trend)" — WEAKLY SUPPORTED: −0.067 from first to last 4 weeks,
   slope p = 0.078 (not significant at 0.05); week-to-week variation is large.
2. "Periodic-1 best; OURS within 0.02 AUC-PR with ≤ 1/2 the retrains" — first part CONFIRMED; second REFUTED:
   OURS recovers only 19% of Periodic-1's gain (+0.008 vs +0.045), gap 0.037, p < 1e-4.
3. "Overall-error detectors fire often" — REFUTED: DDM 1.2, ADWIN 2.8 alarms in 18 weeks. Their PaySim
   false-alarm storm came from PaySim's volume collapse, which IEEE-CIS does not have.
4. "With d = 2, label-based triggers lose more than periodic" — REFUTED: periodic loses the most in absolute
   terms (−0.034), and all strategies converge towards the static model as delay grows.

## Interpretation
- **Drift type decides the best trigger.** PaySim's injected drift is abrupt: a new pattern the model misses
  entirely, which drops recall by 35–50 points in one window, and the gated trigger catches it at once with one
  retrain. IEEE-CIS drift is gradual: recall erodes by a few points per week, so a ≥10-point weekly drop rarely
  happens and the gate keeps the model stale (1.4 retrains in 18 weeks). Frequent periodic retraining, or a more
  sensitive detector (STEPD-fraud), tracks gradual drift better.
- **Efficiency vs. total gain.** OURS has the highest gain per retrain among the label-based triggers
  (0.006, tied with DDM 0.007 and ADWIN-fraud 0.006), but if retraining is cheap, weekly retraining gives
  5× the total gain. The cost model decides.
- **Label delay erodes every strategy.** With a 2-week label delay, even weekly retraining keeps only 25% of its
  gain: the newest labelled week is already stale when it is used.
- **Threshold effect (EXPLORATORY).** At the frozen threshold, every retrain raises recall (0.51 → 0.58–0.68) and
  lowers precision (0.36 → 0.26–0.31), because fraud oversampling and class weighting shift scores upwards.
  AUC-PR, which is threshold-free, is therefore the primary metric; a production loop should re-calibrate the
  threshold after each retrain.
- DROP-only = OURS again (identical in all 15 runs per delay).
