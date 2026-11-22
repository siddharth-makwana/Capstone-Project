# H8 — Retraining every 3 days vs about weekly on IEEE-CIS (CONFIRMATORY protocol, locked before running)

## Motivation (from H5, H6, H7)
On IEEE-CIS (real, gradual drift) the gain of every strategy grows with how often it retrains (H6, Fig. 5),
but the weekly windows used so far make weekly retraining the most frequent option. On PaySim, retraining
every 3 days beat weekly by 9 recall points (H1). Does retraining more often than weekly still pay on real
gradual drift, or does each retrain learn too little from 3 days of data?

## Change (the only one)
IEEE-CIS windows of **3 days** instead of 7. Training period, base model, frozen threshold (0.4752), replay
buffer, retrain routine and trigger parameters are exactly as in H5/H7. The stream covers the same 126 days
(days 56–181) as H5's 18 weeks, now as 42 windows of 3 days (6,609–13,612 transactions and 204–580 fraud
cases each, median 339). 3-day windows span whole days, so the time-of-day effect of H1b does not apply.
Window length 7 must reproduce H5 exactly (checked before running: OURS and Periodic-4, seed 0, identical).

## Grid (135 runs)
- Triggers: **Periodic-1 (every 3 days)**, **Periodic-2 (every 6 days, the weekly stand-in)**, Periodic-4
  (every 12 days), OURS (same parameters: drop ≥ 0.10, z ≥ 2.33, 3 reference windows), Static.
- Retrain data: N = 1 (newest labelled window) and N = all (every labelled window, as H7). Static: N = 1 only.
- Label delay d ∈ {0, 2, 5} windows = 0, 6 and 15 days.
- 5 seeds (bootstrap per window, as H5).

## Metrics
Mean per-window AUC-PR gain over the static model (paired by seed), retrains, alarms (OURS), recall at the
frozen threshold. Weekly H5/H7 runs are shown for context only: per-window averages over 3-day and 7-day
windows are not directly comparable, so the confirmatory comparisons are within H8.

## Predictions
1. At d = 0, N = 1: every 3 days beats every 6 days on gain (paired t-test, p < 0.05).
2. Diminishing returns: Periodic-1's gain is less than twice Periodic-2's (gain per retrain falls).
3. N = all raises the gain of every schedule and of OURS (as in H7); Periodic-1 still beats Periodic-2 at N = all.
4. OURS raises no false-alarm storm: ≤ 6 alarms per run on average at d = 0 (42 windows).
5. At d = 5 (15 days), every trigger keeps less than half of its d = 0 gain.

## Caveat
IEEE-CIS has been analysed in H5–H7, so it is not an untouched test set. Window length 3 days is set by the
user's question and not tuned; all cells are reported.

## Note on smoke tests (written before the grid)
The protocol above was written before any 3-day run. Two single-seed smoke runs (OURS N=1, Periodic-1 N=all, d=0)
were then run only to check the code and timing (~10 min for Periodic-1 N=all); they are not part of the grid
and nothing in the protocol was changed after seeing them.
