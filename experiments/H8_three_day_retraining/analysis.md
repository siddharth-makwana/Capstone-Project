# H8 — Analysis: retraining every 3 days vs about weekly on IEEE-CIS (135 runs, completed 2026-11-23)

IEEE-CIS with 3-day windows (42 windows, days 56–181). Periodic-1 (every 3 days), Periodic-2 (every 6 days, the
weekly stand-in), Periodic-4 (every 12 days) and OURS, each with N ∈ {1, all} retrain windows, plus Static;
5 seeds; label delay d ∈ {0, 2, 5} windows (0 / 6 / 15 days). 135 rows, no duplicate keys.
Gain = mean per-window AUC-PR minus the static model's, paired by seed (sd 0.001–0.005 across seeds).
Results: results/h8_{summary.csv,windows.csv.gz}.

## Gain over static (mean of 5 seeds)

| Trigger | retrains | N=1, d=0 | N=all, d=0 | N=1, d=2 (6 d) | N=all, d=2 | N=1, d=5 (15 d) | N=all, d=5 |
|---|---|---|---|---|---|---|---|
| Periodic-1 (3 d) | 42 | **+0.0427** | **+0.0806** | **+0.0149** | **+0.0464** | +0.0046 | **+0.0267** |
| Periodic-2 (6 d) | 21 | +0.0308 | +0.0693 | +0.0134 | +0.0429 | **+0.0066** | +0.0254 |
| Periodic-4 (12 d) | 10 | +0.0198 | +0.0549 | +0.0101 | +0.0377 | +0.0061 | +0.0222 |
| OURS | 3.6 / 4.6 at d=0 | +0.0096 | +0.0384 | +0.0024 | +0.0204 | −0.0019 | +0.0099 |

Paired Periodic-1 − Periodic-2 (t-test, 5 seeds):

| d | N=1 | N=all |
|---|---|---|
| 0 | +0.0119 (p < 0.001) | +0.0113 (p < 0.001) |
| 2 (6 days) | +0.0016 (p = 0.047) | +0.0036 (p < 0.001) |
| 5 (15 days) | **−0.0019** (p = 0.002) | +0.0013 (p = 0.013) |

Gain per retrain at d = 0, N = 1: Periodic-1 0.0010, Periodic-2 0.0015, Periodic-4 0.0020, OURS 0.0027.
Recall at the frozen threshold (d = 0): N = 1 0.669–0.694; N = all 0.606–0.653; Static 0.511.
Retrain time: about 4 s at N = 1; at N = all it grows to 44–96 s on average (Periodic-1: 42 retrains × 96 s).

## Predictions vs outcome (CONFIRMATORY)
1. At d = 0, N = 1, every 3 days beats every 6 days — **CONFIRMED** (+0.0119, p < 0.001; a 39% larger gain).
2. Diminishing returns: Periodic-1's gain is less than twice Periodic-2's — **CONFIRMED** (ratio 1.39 at N = 1,
   1.16 at N = all). Doubling the retrains buys a 16–39% larger gain; gain per retrain falls with frequency.
3. N = all raises every gain, and Periodic-1 still beats Periodic-2 at N = all — **CONFIRMED** (+0.029 to +0.039 at
   d = 0 for every trigger, all p < 0.001; Periodic-1 − Periodic-2 at N = all +0.0113, p < 0.001).
4. OURS raises ≤ 6 alarms per run at d = 0 — **CONFIRMED** (3.6 at N = 1, 4.6 at N = all; range 3–5 over 42 windows).
5. At d = 5 (15 days) every trigger keeps less than half its d = 0 gain — **CONFIRMED** (it keeps 11–40%; OURS at
   N = 1 falls below the static model, −0.0019).

## What we learned
1. **Yes, retraining every 3 days beats weekly on real gradual drift, but only with fresh labels.** At d = 0 it adds
   +0.012 AUC-PR over the 6-day schedule. The advantage shrinks to +0.002–0.004 with 6 days of label delay, and at
   15 days it reverses for N = 1 (6-day retraining is better, p = 0.002) and nearly vanishes for N = all (+0.001).
   A retrain can only learn what has been labelled, so retraining faster than labels arrive mostly re-learns the same
   data.
2. **Returns diminish.** Each halving of the retrain interval buys less (gain per retrain 0.0020 → 0.0015 → 0.0010),
   and at N = all each retrain also costs more (a 3-day schedule spends 42 × 96 s ≈ 67 min of retraining per stream
   vs ≈ 3 min at N = 1).
3. **Training on every labelled window is the larger lever.** Moving from N = 1 to N = all adds about +0.035 at
   d = 0 to every schedule, three times the gain from halving the interval (+0.012). Periodic-2 at N = all (+0.069)
   beats Periodic-1 at N = 1 (+0.043) with half the retrains. As in H7, it lowers recall at the frozen threshold
   (0.694 → 0.653 for Periodic-1), so the threshold should be re-calibrated on each retrain.
4. **OURS stays quiet but still trails every schedule on gradual drift**, as in H5/H7: at N = all it reaches +0.038
   with 4.6 retrains, almost twice Periodic-4 at N = 1 (+0.020, 10 retrains), but below Periodic-4 at N = all (+0.055,
   10 retrains). Its gain per retrain is still the highest (0.0027 at N = 1, 0.0083 at N = all).

## Caveats
- IEEE-CIS was already analysed in H5–H7, so it is not an untouched test set.
- Per-window averages over 3-day windows are not directly comparable to the weekly H5/H7 numbers; all
  confirmatory comparisons above are within H8.
- Periodic-2 (6 days) stands in for weekly retraining; a true 7-day schedule on 3-day windows is not possible.
- 5 seeds resample within windows (bootstrap); they do not capture variation between data periods.
