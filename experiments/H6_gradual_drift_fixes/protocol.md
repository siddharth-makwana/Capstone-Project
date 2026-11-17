# H6 — Fixing the gated trigger for gradual drift (CONFIRMATORY protocol, locked before running)

## Motivation (from H5)
On IEEE-CIS (real, gradual drift) the gated trigger (OURS) fired 1.4× in 18 weeks and recovered 19% of
weekly retraining's AUC-PR gain. Diagnosis (computed on the static model's weekly recall, before any H6
run): OURS compares each window with a *rolling* reference (last 3 windows), which sinks together with a
slow decline. Against an *anchored* reference (recall right after training), the static model shows a
≥10-point drop in 6 weeks (incl. weeks 18–22, up to 19 points) versus 3 isolated weeks with the rolling one.

## Variants (each changes ONE element of OURS; all parameters fixed here, not tuned)
OURS = one-sided two-proportion z ≥ 2.33 AND drop ≥ 0.10 vs pooled recall of the last 3 windows
(≥ 2 required) scored by the current model.

| Name | Changes | Rule |
|---|---|---|
| **ANCH** | reference | Reference = pooled recall of the first 2 windows scored by the current model after (re)training, then frozen until the next retrain. Same z ≥ 2.33 AND drop ≥ 0.10. |
| **CUSUM-recall** | statistic | Same anchored reference. One-sided CUSUM on the per-window shortfall: S_k = max(0, S_{k−1} + (r_ref − r_k) − κ), κ = 0.025 (half a 5-point target shift), fire when S_k ≥ h = 0.15. Reset on retrain. |
| **HYBRID-k** | adds a floor | OURS, plus a retrain whenever k windows have passed since the last retrain: k = 7 on PaySim (weekly), k = 4 on IEEE-CIS (monthly). Floor retrains are not counted as alarms. |
| **PERSIST** | gate | Rolling reference as OURS, but fires when drop ≥ 0.05 AND z ≥ 1.645 in 2 consecutive windows. |

## Setup
- PaySim: identical to H1 (same seeds 0–9, onsets, patterns, bootstrap, d = 0; magnitudes 0/50/100/200),
  so H1 baselines (OURS, Periodic-*, Static, …) are paired comparisons.
- IEEE-CIS: identical to H5 (5 seeds, d ∈ {0, 1, 2}); H5 baselines are paired comparisons.
- Same retraining routine as every other trigger.

## Pass criteria (a variant passes only if it meets BOTH)
- **IEEE-CIS, d = 0:** AUC-PR gain over static ≥ 0.0225 (half of weekly retraining's +0.045) with
  ≤ 6 retrains (one third of weekly retraining's 18).
- **PaySim, d = 0:** ≤ 0.5 alarms per no-drift run (HYBRID: gate alarms only), mean delay ≤ 0.5 windows,
  miss rate ≤ 0.05, post-onset recall ≥ 0.822 (OURS − 0.01).
All four variants are reported whether they pass or fail.

## Predictions
1. ANCH passes PaySim (abrupt drift still trips it at once) and reaches ≥ 0.015 gain on IEEE-CIS;
   whether it reaches 0.0225 is uncertain.
2. CUSUM-recall behaves like ANCH on IEEE-CIS (same reference, different accumulation) with slightly
   more retrains.
3. HYBRID-4 gains about Periodic-4 + OURS on IEEE-CIS (≈ +0.02) at ≈ 5 retrains; passes PaySim
   (the floor adds ≈ 2 retrains per 17-day run but no alarms).
4. PERSIST fails IEEE-CIS: with a rolling reference the boiling-frog problem remains, and the lower gate
   mostly adds PaySim false alarms.

## Overfitting caveat
The diagnosis above was made on IEEE-CIS, so IEEE-CIS is not an untouched test set for H6. Parameters are
fixed here from first principles (CUSUM κ = δ/2), not fitted. A clean confirmation needs a third dataset
none of the variants were designed on (BAF — requires a manual Kaggle download).
