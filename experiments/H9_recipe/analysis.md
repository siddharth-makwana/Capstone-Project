# H9 — Analysis: the full recipe as one system (360 runs, completed 2026-12-05)

IEEE-CIS: 8 arms × 5 seeds × d ∈ {0, 2} (80 runs). PaySim: 7 arms × 40 scenarios, d = 0, frozen threshold
(Amendment A1) (280 runs). No duplicate keys. Raw numbers: results/h9_analysis_output.txt (script: code/analyse.py).
Gain = mean per-window AUC-PR minus the static model's, paired by seed.

## Verdict against the locked criteria: RECIPE PASSES — and is, in effect, the best of two simple strategies

| Criterion (locked) | Bar | RECIPE | |
|---|---|---|---|
| IEEE-CIS gain, d=0 | ≥ +0.0225 | **+0.0349** | pass |
| IEEE-CIS retrains | ≤ 6 | 4.2 (4.0 floor, 0.2 alarms) | pass |
| beats "−floor" (OURS, all windows) | paired p < 0.05 | +0.0094, p < 0.0001, 5/5 seeds | pass |
| ≥ Periodic-4 (all) − 0.005 | | +0.0008 (p = 0.37) | pass |
| PaySim false alarms / no-drift run | ≤ 0.5 | 0.1 | pass |
| PaySim detection delay | ≤ 0.5 | 0.0 | pass |
| PaySim miss rate | ≤ 0.05 | 0.033 | pass |
| PaySim post-onset recall | ≥ 0.822 | 0.829 | pass |

## Arms (means)

IEEE-CIS (d = 0 / d = 2 gain; retrains at d = 0; recall and share of transactions flagged at d = 0):

| Arm | gain d=0 | gain d=2 | retrains | recall | flagged |
|---|---|---|---|---|---|
| **RECIPE** | **+0.0349** | +0.0147 | 4.2 | 0.574 | 6.2% |
| −floor (OURS, all windows) | +0.0255 | +0.0133 | 2.0 | 0.562 | 6.0% |
| −all (newest window only) | +0.0184 | +0.0077 | 4.2 | 0.562 | 6.2% |
| −recal (frozen threshold) | +0.0341 | +0.0152 | 4.0 | 0.590 | 6.8% |
| −keep (floor resets reference) | +0.0341 | +0.0139 | 4.0 | 0.573 | 6.2% |
| Periodic-4 (all) | +0.0341 | +0.0188 | 4.0 | 0.573 | 6.2% |
| Periodic-1 (all) | +0.0676 | +0.0265 | 18 | 0.607 | 6.2% |
| OURS, newest window, frozen (H5) | +0.0084 | +0.0029 | 1.4 | 0.621 | 9.3% |

PaySim (drift runs; false alarms from no-drift runs):

| Arm | FA | delay | miss | recall | retrains |
|---|---|---|---|---|---|
| **RECIPE** | 0.1 | 0.0 | 0.033 | 0.829 | 2.6 |
| −floor | 0.0 | 0.0 | 0.033 | 0.825 | 1.0 |
| −all | 0.1 | 0.0 | 0.033 | 0.835 | 2.6 |
| −keep (floor resets reference) | 0.1 | 0.0 | **0.433** | 0.766 | 2.2 |
| Periodic-7 (all) | — | 3.6 | **0.600** | 0.716 | 2.0 |
| Periodic-1 (all) | — | 0.0 | 0.000 | 0.833 | 17 |
| OURS, newest window (H1) | 0.0 | 0.0 | 0.033 | 0.832 | 1.0 |

## Predictions (written before the grid)
1. RECIPE passes every criterion — **CONFIRMED** (table above).
2. "−keep" fails the PaySim miss bar (> 0.20) — **CONFIRMED**: 0.433, 13 of 30 drifts missed against 1 of 30 for
   RECIPE; post-onset recall 0.766 vs 0.829. Keeping the reference across a floor retrain is what removes the
   blind spot found in H6.
3. "−all" fails the IEEE-CIS gain bar — **CONFIRMED** (+0.0184 < +0.0225).
4. "−recal" has lower recall than RECIPE, flags further from q, same gain — **PARTLY**: the flagged share drifts
   (6.8% vs 6.2%) and the gain is the same (+0.0341 vs +0.0349, p = 0.37), but recall is **higher** without the
   budget (0.590 vs 0.574, paired p = 0.0002, 5/5 seeds): the frozen threshold simply flags 10% more.
   The clause on recall was **refuted**.
5. RECIPE is first or second cheapest on both datasets at R = 1000 — **REFUTED**: fourth of 8 on IEEE-CIS
   (d = 0) and fourth of 7 on PaySim drift runs. Periodic-1 is the most expensive arm only at R = 10,000.
6. At d = 2 every gain falls and RECIPE's lead over Periodic-4 shrinks — **CONFIRMED** and stronger than
   predicted: RECIPE falls to +0.0147 and is now **behind** Periodic-4 (−0.0041, p = 0.006, 0/5 seeds).

## What we learned
1. **The recipe works as one system, because each regime needs a different half of it.**
   - Gradual drift (IEEE-CIS): Periodic-4 (all) is as good as RECIPE (+0.0341 vs +0.0349, p = 0.37). The gate
     fires 0.2 times per run; the gain comes from the floor and from training on all windows.
   - Abrupt drift (PaySim): the schedule at the same frequency (Periodic-7) misses 60% of drifts and detects 3.6
     days late; RECIPE detects in the onset window, as the gate alone does, with recall +0.113 above Periodic-7.
   - Neither single piece covers both: Periodic-4/7 fails PaySim, OURS on the newest window fails IEEE-CIS
     (+0.0084). RECIPE ties the best simple strategy in each regime.
2. **The gate adds nothing on gradual drift; the floor adds nothing on abrupt drift except cost.** On PaySim the
   floor retrains (1.6 per drift run) cost recall slightly (−0.007 against "−all" at N = 1 is the effect of N,
   not of the floor) and add 1.6 retrains over OURS alone. The recipe is insurance, not a gain on either dataset
   individually.
3. **Keeping the reference across scheduled retrains matters only for abrupt drift** (13 vs 1 misses on PaySim;
   no difference on IEEE-CIS, where the gate rarely fires and "−keep" equals Periodic-4 exactly).
4. **Training on every labelled window is necessary for the gradual-drift gain** (+0.0349 vs +0.0184 at N = 1),
   and costs only −0.007 recall on abrupt drift (0.829 vs 0.835).
5. **The alert budget is a capacity control, not an accuracy gain.** At the same AUC-PR it lowers recall by 1.6
   points and raises precision (0.351 vs 0.330). The frozen threshold's problem is bigger for the H5 setting
   (OURS on the newest window flags 9.3% of transactions, 50% above the 6.2% base level), which the budget
   removes. It cannot be used when an attack raises fraud volume (Amendment A1: recall fell to 0.31 on PaySim).
6. **Label delay hurts the recipe more than a plain schedule** (d = 2: RECIPE +0.0147, Periodic-4 +0.0188),
   because a floor counted in labelled windows fires later than a calendar schedule.

## Cost (relative prices: 100 per missed fraud, 5 per flagged transaction, R per retrain)
- Which arm is cheapest depends on the retrain price R and mostly on the threshold, because a 20:1 loss-to-review
  ratio rewards flagging more. "−recal" is cheaper than RECIPE at every R (IEEE d = 0: 708.7k vs 722.2k at
  R = 1000) and OURS on the newest window with the frozen threshold is cheaper still (711.7k) despite the lowest
  AUC-PR, because it flags 9.3% of transactions. Cost therefore compares thresholds as much as models; equal-budget
  arms (the five with the alert budget) are the fair comparison.
- Among equal-budget arms on IEEE-CIS (d = 0), Periodic-1 is cheapest while a retrain is cheap; **RECIPE becomes
  cheaper than Periodic-1 once a retrain costs more than ≈ 3,300 (≈ 33 missed frauds) at d = 0 and ≈ 1,900 at
  d = 2.** On PaySim RECIPE is cheaper than Periodic-1 already at R = 0 (200.3k vs 208.4k) and at R = 1000
  (202.9k vs 225.4k) and far cheaper than Periodic-7 (239.7k), which misses most drifts.
- RECIPE ≈ Periodic-4 in cost on IEEE-CIS (718.0k vs 719.7k at R = 0).

## Caveats
- IEEE-CIS was already analysed in H5–H8; F = 4/7, the budget rule and the prices were fixed in advance, not tuned.
- The cost model uses invented relative prices; the conclusions on cost are about the shape (break-even R), not
  the amounts.
- RECIPE's PaySim recall bar (0.822) was passed by 0.007; the margin is thin, as in H7.
- Amendment A1 (budget on IEEE-CIS only) was made after single-seed smoke tests and before any grid run.
- PaySim keeps a frozen threshold, so the "re-calibrate after each retrain" advice is not tested there.
