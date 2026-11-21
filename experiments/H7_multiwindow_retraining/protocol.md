# H7 — More learning per retrain: train on the last N labelled windows (CONFIRMATORY protocol, locked before running)

## Motivation (from H5, H6)
Under gradual drift (IEEE-CIS) the gain of every trigger tracks how *often* it retrains (H6, Fig. 5).
Every retrain so far learns from the replay buffer plus only the **newest** labelled window. If each
retrain also used the windows since the previous retrain, a rarely firing trigger might capture most of
the gradual change it has missed, so that fewer retrains give more gain.

## Change (the only one)
Retraining data = replay buffer + the last **N** labelled windows instead of the last 1. Each window
contributes exactly what one window contributes today (all of its fraud ×6, up to 20,000 legit rows),
so N windows contribute N times as much recent data. N = 1 is the existing setting and must reproduce
H5/H1 exactly (checked before running).

N ∈ {1 (reference, from H5/H1), 2, 4, all (expanding: every labelled window since the stream began)}.

## Triggers
OURS (gated), Periodic-4 (IEEE-CIS) / Periodic-7 (PaySim), Periodic-1 (both). Thresholds and every other
setting are as in H5/H1.

## Data
- IEEE-CIS: as H5 (5 seeds, 18 weekly windows), label delay d ∈ {0, 2} weeks.
- PaySim: as H1 (10 seeds, no drift + magnitudes 50/100/200), d = 0. This is a check that more windows do
  not dilute an abrupt new pattern (older windows contain no injected fraud).

## Success criterion (same bar as H6)
H7 succeeds if, for some N, **OURS** reaches an IEEE-CIS gain ≥ +0.0225 over static with ≤ 6 retrains
(d = 0) **and** keeps PaySim performance (≤ 0.5 alarms per no-drift run, delay ≤ 0.5, miss ≤ 0.05,
recall ≥ 0.822).

## Predictions
1. On IEEE-CIS, gain per retrain rises with N for every trigger (1 < 2 < 4 ≤ all).
2. OURS with N = 4 or all reaches +0.015 to +0.025; whether it clears +0.0225 is uncertain.
3. Periodic-1 gains little from larger N (it already retrains every week, so the extra windows are older).
4. On PaySim, larger N slightly lowers recall on the new pattern (dilution by pre-onset windows): OURS
   still passes at N = 2 and 4, but may fail at N = all.

## Caveat
As with H6, IEEE-CIS informed this hypothesis, so it is not an untouched test set. N is set a priori
and not tuned; all N are reported.
