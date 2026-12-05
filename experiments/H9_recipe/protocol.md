# H9 — The full recipe, tested as one system (CONFIRMATORY protocol, locked before running)

## Why this experiment
H1–H8 each tested one piece. The paper's practical advice (Discussion) is a combination that has never been
run together: a gated trigger for abrupt attacks + a periodic floor that does not reset the trigger's
reference (H6 blind spot) + retraining on all labelled windows (H7) + re-calibrating the decision threshold
after each retrain (H7/H8 calibration shift). H9 runs that combination ("RECIPE") on both datasets, removes
one part at a time, compares it with the best simple schedules, and prices the result.

## The recipe (fixed before running; nothing here is tuned)
1. **Trigger**: OURS (z ≥ 2.33 and drop ≥ 0.10, 3-window reference) — unchanged.
2. **Floor**: a retrain is forced once F labelled windows have passed since the last retrain.
   F = 4 on IEEE-CIS (weekly windows), F = 7 on PaySim (daily windows) — the H6 HYBRID values.
   **A floor retrain keeps the trigger's reference history** (the detector is not re-created; only the floor
   counter restarts). An alarm retrain re-creates the detector as before (its reference holds the degraded
   recall). After a floor retrain the new model's windows are therefore compared with the pre-retrain
   reference, so drift that starts just after the retrain is still seen.
3. **Retrain data**: replay buffer + every labelled window since the stream began (N = all, as H7).
4. **Threshold = fixed alert budget.** Before the first retrain the frozen threshold applies (unchanged).
   After any retrain, each window flags its top q fraction of transactions by score, where q is the share the
   base model flags at the frozen threshold on the **first stream window** (week 8 / day 0). This uses
   no labels and no scores of training rows, so it cannot leak; it is "analyst capacity stays constant".

## Arms
| id | trigger | floor reset? | retrain data | threshold |
|---|---|---|---|---|
| RECIPE | OURS + floor | keeps reference | all | budget |
| −floor | OURS | – | all | budget |
| −all (N=1) | OURS + floor | keeps | newest | budget |
| −recal | OURS + floor | keeps | all | frozen |
| −keep (HYBRID) | OURS + floor | **resets** | all | budget |
| Periodic-4 (IEEE) / Periodic-7 (PaySim) | schedule | – | all | budget |
| Periodic-1 | schedule | – | all | budget |
| OURS N=1 | OURS | – | newest | frozen (the H5/H1 setting) |

## Data
- IEEE-CIS: as H5/H7 (18 weekly windows, 5 seeds), label delay d ∈ {0, 2}. 8 arms × 5 seeds × 2 = 80 runs.
- PaySim: as H1/H7 (10 seeds × {no drift, magnitude 50, 100, 200}, onsets as H1), d = 0. 7 arms × 40 = 280 runs
  (no "−recal" arm: see Amendment).

## Metrics
IEEE-CIS: mean per-window AUC-PR gain over the static model (paired by seed), retrains, alarms, floor
retrains, recall, flagged share. PaySim: false alarms (no drift), detection delay, miss rate, post-onset
recall, retrains. Both: **cost** per stream = 100 × missed frauds + 5 × flagged transactions + R × retrains,
for R ∈ {0, 100, 1000, 10000}; headline R = 1000 (a retrain = validation, approval and compute ≈ ten analyst
reviews of a fraud-sized loss). Units are relative; the point is the ranking of arms and how it changes with R.
The prices are set here, before any run, and not tuned.

## Pass criterion for the recipe thesis (all must hold for RECIPE; d = 0)
- **IEEE-CIS**: gain ≥ +0.0225 with ≤ 6 retrains (the H6/H7 bar), **and** gain greater than "−floor"
  (OURS N=all, budget) by a paired t-test p < 0.05, **and** gain ≥ Periodic-4 (all) − 0.005.
- **PaySim**: ≤ 0.5 false alarms per no-drift run, mean delay ≤ 0.5 windows, miss rate ≤ 0.05,
  post-onset recall ≥ 0.822.
If IEEE-CIS passes but "−floor" is not beaten, the claim is restricted to "ties OURS N=all". If PaySim
fails, the claim is restricted to gradual drift. Both outcomes are reported as they are.

## Predictions
1. RECIPE passes every criterion above.
2. "−keep" (HYBRID, floor resets the reference) fails the PaySim miss bar (miss rate > 0.20, as in H6) —
   the blind spot is what keeping the reference removes.
3. "−all (N=1)" fails the IEEE-CIS gain bar (< +0.0225).
4. "−recal" has lower mean IEEE-CIS recall than RECIPE (paired, d = 0), while its flagged share drifts
   further from q than RECIPE's; AUC-PR gain is about equal (the budget changes the cut-off, not the model).
5. At R = 1000 RECIPE has the lowest or second-lowest total cost of the 8 arms on both datasets; Periodic-1
   becomes the most expensive arm once R ≥ 1000.
6. At d = 2 every IEEE-CIS gain is lower than at d = 0 and RECIPE's lead over Periodic-4 (all) shrinks.

## Caveats (stated before running)
IEEE-CIS has been analysed in H5–H8, so it is not an untouched test set; F, N, q and the prices are set a
priori, not tuned; the budget rule is one of several possible re-calibrations. The cost model is a
sketch with relative prices, not a bank's loss data.

## Checks before the grid (not part of it)
Defaults (no floor-keeping, frozen threshold) must reproduce H5/H1 exactly (OURS N=1, seed 0 on both
datasets). Two single-seed smoke runs then test the new code paths only.

## Amendment A1 (written after the single-seed smoke tests, before any grid run)
The smoke test on PaySim (seed 3, magnitude 100, N = all) gave post-onset recall **0.31** with the alert
budget, against about 0.84 with the frozen threshold. The injected attack adds ~100 fraud rows per day, so a
budget fixed at the base alert volume caps recall by construction. A fixed alert budget is a valid business
constraint only when fraud prevalence is steady, which holds on IEEE-CIS (3.5 %) and not under an abrupt new
attack. Therefore: **the alert budget is applied on IEEE-CIS only; every PaySim arm keeps the frozen
threshold 0.7** (so the PaySim "−recal" arm does not exist and the PaySim recall bar is unchanged). The
recipe's part 4 is then "keep alert volume constant when prevalence is stable", and the paper must say
that a budget cannot be combined with abrupt drift. The same smoke test showed on IEEE-CIS (seed 0) that the
budget gave *lower* recall than the frozen threshold (0.576 vs 0.594) because the frozen threshold flags more
after each retrain (1,426 vs 1,296 per window). Prediction 4 (written before) is **not** changed; its recall
clause looks wrong for seed 0 and the analysis will report it as it comes out.
