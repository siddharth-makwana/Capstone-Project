# H1b — Analysis: small windows (360 runs, completed 2026-11-22)

6 triggers × {no drift, m_day = 100, 200} × 10 seeds × window ∈ {6 h, 2 h}. 24 h rows are the H1 runs.
No duplicate keys. Results: results/h1b_{summary,windows}.*

## Headline: sub-daily windows break every recall trigger — because of time of day, not sampling noise

False alarms per 17-day no-drift stream (share of runs with ≥ 1 in every sub-daily cell: 100%, except Static):

| Trigger | 24 h | 6 h | 2 h |
|---|---|---|---|
| OURS | 0.0 | 15.3 | 18.7 |
| DROP-only | 0.0 | 15.7 | 29.8 |
| OURS-z-only | 0.7 | 15.3 | 18.8 |
| HDDM_A-fraud | 0.0 | 3.2 | 5.4 |
| DDM-fraud | 0.5 | 8.3 | 12.3 |

Drift runs (m_day = 100, 200; 20 runs per cell):

| Trigger | delay h (24/6/2) | miss (24/6/2) | post-onset recall (24/6/2) | retrains (24/6/2) |
|---|---|---|---|---|
| OURS | 0 / 10.8 / 23.9 | 0 / 0 / 0.10 | 0.842 / 0.845 / 0.729 | 1.0 / 13.4 / 15.1 |
| DROP-only | 0 / 9.6 / 5.2 | 0 / 0 / 0 | 0.842 / 0.848 / 0.761 | 1.0 / 13.7 / 28.4 |
| HDDM_A-fraud | 0 / 2.3 / 7.6 | 0 / 0.10 / 0 | 0.841 / 0.826 / 0.759 | 1.1 / 3.4 / 5.2 |
| DDM-fraud | 1.2 / 9.3 / 6.2 | 0 / 0 / 0 | 0.839 / 0.845 / 0.757 | 2.1 / 11.9 / 10.4 |
| Static | — | 1 / 1 / 1 | 0.527 / 0.520 / 0.508 | 0 |

Paired DROP-only − OURS false alarms (Wilcoxon over 30 runs per window size): 24 h 0.0; 6 h +0.2 (p = 0.06);
2 h +6.8 (p < 0.001).

## Mechanism (EXPLORATORY diagnosis, OURS no-drift runs)
Static-model recall depends on time of day: ≈ 0.97–1.0 for night windows (00–08 h) and ≈ 0.66–0.74 for day
windows. This is the PaySim `hour_of_day` artifact found in H2 (fraud is injected uniformly over 24 h, legit
traffic is diurnal). A 3-window rolling reference made of night windows is then compared with the first day
window, a ~25-point "drop" that is real and highly significant. Alarm rate by window start: 6 h windows —
00 h 0%, 06 h 2.5%, **12 h 68%**, 18 h 24%; 2 h windows — 00–06 h 0%, **08 h 55%, 10 h 42%**, later ≤ 4%.
Fraud counts per window are flat (≈ 65 and ≈ 22), so sampling noise is not the driver.

## Predictions vs outcome (CONFIRMATORY)
1. DROP-only raises clearly more false alarms than OURS at 6 h and 2 h — PARTLY CONFIRMED: not at 6 h
   (15.7 vs 15.3, p = 0.06), yes at 2 h (29.8 vs 18.7, p < 0.001). The z-test starts to matter only at ≈ 22
   fraud cases per window.
2. OURS keeps ≤ 1 false alarm per no-drift stream at every window size — REFUTED (15–19), for the seasonal
   reason above rather than noise.
3. OURS-z-only converges to OURS at 2 h — CONFIRMED (already identical at 6 h): with few positives the z-test
   alone demands drops larger than 10 points, so the effect-size gate becomes redundant.
4. Smaller windows shorten detection delay in hours — REFUTED for OURS (0 h → 10.8 h → 23.9 h; 10% misses at
   2 h). Constant false-alarm retrains keep resetting the reference (post-retrain blind spot, H6), and an
   injected drop of the same daily size is masked by the diurnal swing.

## What we learned
1. **The monitoring window must span the seasonal cycle (here, one day), or the reference must be seasonally
   matched** (e.g. compare with the same hours of previous days). This is a design rule for any windowed
   performance trigger, not a PaySim quirk only: real card traffic is also diurnal.
2. **With daily windows the significance test is redundant; it starts to matter at ≈ 20 positives per window**,
   where it halves DROP-only's false alarms (29.8 → 18.7). The effect-size gate and the z-test are each
   redundant in a different regime: gate dominates with many positives, z-test with few.
3. False-alarm retrains are cheap in recall here (no-drift recall 0.824 vs static 0.813 at 6 h), so the cost of
   seasonal false alarms is compute and validation load, not accuracy; under drift at 2 h they do cost recall
   (OURS 0.729 vs 0.842 at 24 h).
4. Least-affected baseline: HDDM_A-fraud (3–5 false alarms), because its bound accumulates over many
   transactions rather than comparing short windows.

## Caveats
- The diurnal pattern is partly a simulator artifact (H2); real data would show a weaker but non-zero effect.
- Thresholds were not re-tuned for small windows, as pre-registered.
- A seasonally matched reference was not tested (would be a new pre-registered hypothesis).
