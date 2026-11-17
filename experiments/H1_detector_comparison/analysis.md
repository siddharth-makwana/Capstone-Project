# H1 — Analysis (720 runs, label delay 0, completed 2026-11-17)

Files: `results/h1_summary.csv` (720 runs), `results/h1_windows.csv.gz`, `results/h1_d0_table.csv`,
`h1_d0_by_magnitude.csv`, `h1_d0_wilcoxon_recall.csv`, `h1_d0_friedman.txt`; figures in `paper/v2/figures/`.

## Main table (means over 30 drift runs; no-drift FA over 10 runs)

| Trigger | FA / no-drift run | runs with ≥1 FA | delay | miss | post-onset recall | retrains |
|---|---|---|---|---|---|---|
| **OURS** (z≥2.33 & drop≥0.10) | **0.0** | 0/10 | **0.00** | 0.033 | 0.832 | **0.97** |
| DROP-only (drop≥0.10) | 0.0 | 0/10 | 0.00 | 0.033 | 0.832 | 0.97 |
| OURS-z-only | 0.7 | 6/10 | 0.00 | 0.100 | 0.813 | 1.30 |
| HDDM_A-fraud | 0.0 | 0/10 | 0.17 | 0.000 | 0.834 | 1.03 |
| DDM-fraud (DDM-OCI-style) | 0.5 | 2/10 | 0.23 | 0.033 | 0.832 | 1.93 |
| ADWIN-fraud | 0.0 | 0/10 | 0.77 | 0.000 | 0.821 | 1.00 |
| STEPD-fraud | 2.5 | 10/10 | 0.21 | 0.067 | 0.822 | 3.60 |
| DDM / EDDM / ADWIN / PH (overall error) | 8.1 / 14.1 / 4.9 / 5.7 | 10/10 each | 0.7–1.9 | 0–0.17 | 0.78–0.82 | 4.7–15.4 |
| HDDM_A / HDDM_W (overall error) | 1.1 / 1.5 | 10/10 | 4.0 / 7.9 | 0.57 / 1.00 | 0.72 / 0.59 | 2.1 / 2.4 |
| KS-scores (label-free) | 5.0 | 10/10 | 1.10 | 0.000 | 0.799 | 5.0 |
| Periodic-1 / -3 / -7 | 17 / 5 / 2 | — | 0 / 0.9 / 3.6 | 0 / 0 / 0.6 | 0.836 / 0.806 / 0.717 | 17 / 5 / 2 |
| Static | 0 | — | — | 1.0 | 0.579 | 0 |

Friedman on utility (recall − 0.02·retrains): χ²=428.5, p=2e−80, k=18, n=30, Nemenyi CD=4.81.
Mean ranks: DROP-only 3.15, OURS 3.15, HDDM_A-fraud 3.25, DDM-fraud 4.45, ADWIN-fraud 4.50,
OURS-z-only 4.55, STEPD-fraud 7.38 (all within CD of the best) … Periodic-1 16.95 (last: recall is
best but 17 retrains).

Wilcoxon (recall, OURS − X): vs Periodic-1 −0.004 (p=0.12, n.s.); vs HDDM_A-fraud −0.001 (p=0.35);
vs DDM-fraud +0.000 (p=0.10); vs STEPD-fraud +0.010 (p=0.07); vs ADWIN-fraud +0.011 (p=0.016);
vs DDM +0.050 (p=4e−4); vs ADWIN +0.051 (p<1e−4); vs Periodic-3 +0.027 (p=1e−4); vs Static +0.253.

## Predictions vs outcome (CONFIRMATORY)
1. "Overall-error detectors miss or lag" — PARTLY. They mostly do detect (miss 0–17%) but raise
   5–14 false alarms per 17-day no-drift run (every run), so they retrain 5–15×; HDDM_A/W mostly miss.
2. "Fraud-class streaming detectors detect fast but raise more false alarms than OURS" — REFUTED for
   HDDM_A-fraud and ADWIN-fraud (0 false alarms), supported for STEPD-fraud (2.5/run) and weakly for
   DDM-fraud (0.5/run). OURS is tied with the best fraud-class detectors, not better.
3. "OURS ~0 FA, delay 0–1, may miss at m=50" — CONFIRMED (0 FA, delay 0, single miss at m=50).
4. "Periodic-1 matches recall with 3–5× more retrains" — CONFIRMED and stronger: 17.5× more retrains
   for a non-significant +0.004 recall.

## EXPLORATORY findings
- **The significance test is redundant at daily windows**: DROP-only == OURS in all 40 scenarios. The
  effect-size gate does the work; removing it (OURS-z-only) gives false alarms in 6/10 no-drift runs
  because large windows make small drops "significant". The z-test should matter only when windows hold
  few fraud cases (smallest window here: 37) → follow-up H1b with smaller windows.
- **Class-conditioning is the decisive design choice**: every fraud-class trigger beats every
  overall-error trigger on false alarms and cost. Overall error on PaySim is dominated by false positives
  whose rate tracks legit volume (0–574k/day), so error-rate detectors read volume shift as drift.
- **No forgetting with replay (H4)**: recall on the original (non-injected) fraud after retraining is
  0.82 for every retrained trigger vs 0.814 for the static model → H4 supported.
- The label-free KS trigger is unusable on PaySim (fires at every opportunity).
