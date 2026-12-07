# H10 — Results: do the trigger findings hold for LightGBM and XGBoost? (IEEE-CIS)

Grid: 7 arms × 2 families × 5 seeds × 2 label delays = 140 runs, all finished, no duplicates.
Output of `analyse.py`: `results/h10_analysis_output.txt`. RF numbers are the H9 results, not re-run.
ARF was **not run** (no timing was done; see "Not done"). Protocol unchanged (no amendments).

## Verdict on the pre-registered criteria (d = 0, 5 seeds, paired t-test)

| Criterion | LightGBM | XGBoost |
|---|---|---|
| 1 Static < OURS-N1 < Periodic-4 < Periodic-1, p < 0.05 | PASS (+0.0245, +0.0352, +0.0472; p ≤ 0.0005) | PASS (+0.0129 p=0.017, +0.0417, +0.0471; p ≤ 0.0005) |
| 2 \|RECIPE − Periodic-4\| ≤ 0.005 | PASS (+0.0011) | PASS (+0.0007) |
| 3 RECIPE − OURS-N1 ≥ +0.015 and RECIPE − RECIPE-N1 ≥ +0.005 | PASS (+0.0363, +0.0202) | PASS (+0.0424, +0.0170) |
| 4 RECIPE ≤ 1.0 alarms per stream | PASS (0.2) | PASS (0.2) |

All four criteria hold for both models. By the protocol, the paper may say the H9 conclusions hold for three tree
families (RF, LightGBM, XGBoost) on IEEE-CIS. This is one stream, reused since H5, with fixed untuned hyperparameters.

## Mean AUC-PR gain over each model's own Static run (d = 0)

| Arm | RF (H9) | LightGBM | XGBoost |
|---|---|---|---|
| Static AUC-PR (level) | 0.4678 | 0.4751 | 0.4767 |
| OURS-N1 | +0.0084 | +0.0245 | +0.0129 |
| RECIPE | +0.0349 | +0.0607 | +0.0553 |
| RECIPE-N1 | n/a | +0.0405 | +0.0383 |
| Periodic-4 | +0.0341 | +0.0596 | +0.0546 |
| Periodic-1 | +0.0676 | +0.1068 | +0.1017 |
| ADWIN | n/a | +0.0185 | +0.0229 |

Retrains per stream: RECIPE 4.2, Periodic-4 4.0, Periodic-1 18. RECIPE raises 0.2 alarms per stream.
Cost at R = 1000 (d = 0): Periodic-1 is cheapest for both (640k / 647k), then RECIPE ≈ Periodic-4
(687k / 692k), then RECIPE-N1, OURS-N1, ADWIN, Static (779k / 786k). The Periodic-1 lead disappears by
R = 10000 (RECIPE 725k vs Periodic-1 802k for LightGBM).

## Predictions

1. Static AUC-PR higher for LGBM/XGB than RF: **true but small** (+0.007 and +0.009; seeds are bootstrap noise only, not tested).
2. Criteria 1, 2, 4 hold for both; criterion 3 least certain: **all four held, criterion 3 with margin**.
3. Retraining gain smaller for GBDT than RF: **false**. Gains are larger: Periodic-1 +0.107 / +0.102 vs RF +0.068; RECIPE +0.061 / +0.055 vs +0.035.
   The stronger base model did not leave less room; retraining helps the GBDTs more.
4. ADWIN not better than OURS-N1: **mixed**. LightGBM −0.0060 (p=0.25); XGBoost +0.0100 (p=0.12). Neither difference is significant at 5 seeds.
5. ARF: **not tested**.
6. Gains lower at d = 2 than at d = 0 for every arm: **true** for both models.

## Findings not anticipated by the protocol (reported, not claimed in advance)

- At d = 2, RECIPE is significantly below Periodic-4 for both GBDTs (−0.0096 p=0.0008; −0.0113 p=0.0002; 0/5 seeds),
  a larger gap than for RF (−0.0041). Criterion 2 was only pre-registered at d = 0. RECIPE does 3.0 retrains vs 4.0
  at d = 2 (labels arrive late, so fewer floors fit in the stream). The recipe's "≈ Periodic-4" is a d = 0 statement.
- At d = 2 the cost ranking (R = 1000) is Periodic-1 < Periodic-4 < RECIPE for both models; RECIPE is not cost-competitive there.
- The OURS-N1 gain is larger for GBDTs than RF (LightGBM +0.0245 vs +0.0084), so the trigger-only arm is relatively less weak, though RECIPE still beats it by +0.036 / +0.042.

## Not done / caveats

- ARF was not timed or run (the 2-hour feasibility check was not performed). The paper must say ARF was not run.
- IEEE-CIS only; PaySim excluded by protocol. IEEE-CIS is not an untouched test set (reused H5–H9).
- Hyperparameters are one fixed choice; a tuned GBDT could differ. Seeds measure bootstrap sampling noise only; 5 seeds.
- Gains are relative to each model's own Static run, so they are not comparable as absolute AUC-PR across models.
