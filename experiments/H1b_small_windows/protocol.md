# H1b — Does the significance test matter in small windows? (CONFIRMATORY protocol, locked before running)

## Motivation (from H1)
With daily windows (37–700 fraud cases each), DROP-only (recall drop ≥ 10pp) produced exactly the
same alarms as OURS (drop ≥ 10pp AND one-sided z ≥ 2.33) in all 40 scenarios; the z-test was
redundant. The z-test exists to stop sampling noise from firing the trigger, which should only
matter when windows hold few fraud cases.

## Question
As the number of fraud cases per window shrinks, does DROP-only start raising false alarms while
OURS does not? At what window size does the z-test become necessary?

## Setup
Identical to H1 (same model, retrain routine, seeds 0–9, bootstrap, pattern draws, onset day
U{18..24}, label delay 0) except the window length: 24 h (reference = H1), 6 h and 2 h.
PaySim fraud arrives at ~265/day, so windows hold ≈ 66 (6 h) and ≈ 22 (2 h) real fraud cases
on average. Injected magnitude is scaled to keep the same daily rate (m_day × hours/24 per
window, m_day ∈ {100, 200}); onset is the first window of the onset day. No-drift runs as in H1.
Detector parameters (z = 2.33, drop = 0.10, 3 reference windows, ≥ 2 required) are NOT re-tuned.

Triggers: OURS, DROP-only, OURS-z-only, HDDM_A-fraud, DDM-fraud, Static.
(Periodic schedules excluded: retraining every 2 h = 200+ retrains per run.)

## Metrics
False alarms per 17-day no-drift stream (and share of runs with ≥ 1), detection delay in hours,
miss rate (no alarm within 72 h of onset), post-onset recall, retrains.

## Predictions
1. At 6 h and 2 h, DROP-only raises clearly more false alarms than OURS (binomial s.d. of recall
   with n ≈ 22 is ≈ 0.085, so 10pp drops happen by chance).
2. OURS keeps ≤ 1 false alarm per 17-day no-drift stream at every window size.
3. OURS-z-only (no drop gate) is worst at 24 h (H1) but converges towards OURS at 2 h, because the
   z-test alone already requires large drops when n is small.
4. Smaller windows shorten detection delay in hours for OURS (drift is caught within the onset day).
