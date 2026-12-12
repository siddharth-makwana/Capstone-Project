# H11 — Result: Elliptic fails the pre-registered fitness gate (no grid was run)

## Outcome
The registered gate (protocol, "Fitness gate") is evaluated on the RF Static arm: mean per-window AUC-PR in
steps 36–42 must be at least 0.05 lower than in steps 16–25, mean over 5 seeds (week = step − 1, so weeks 15–24
and 35–41). Result (`code/gate.py`, `results/h11_gate_output.txt`):

| | steps 16–25 | steps 36–42 | drop |
|---|---|---|---|
| RF Static, mean of 5 seeds | 0.8739 | 0.8768 | **−0.0029** (needs ≥ +0.05) |

Per-seed drops lie between −0.010 and +0.008. **Gate: FAIL.** By the protocol, "Elliptic is not a suitable
retraining testbed" and no H11 result is used as support for any claim. The 210-run grid was not run.
Prediction 1 (the gate passes) was wrong. Ranking is unchanged up to step 42: the static model's AUC-PR drops only
at step 43 and later (≈0.05 at step 43, 0.01–0.15 in steps 44–49), outside the headline range declared in advance.

## Second problem found in the one-seed smoke test (seed 0, d = 0, Static and RECIPE, three families; code path only)
- With the registered threshold rule (fit on steps 1–14, cutoff at 0.6 recall on step 15, refit on steps 1–15) the
  frozen cutoff is 0.997 (RF) and 1.0 (LightGBM, XGBoost). The training period is almost separable, so the cutoff
  sits in the saturated tail. From step 17 the Static arm flags no transaction in any family (recall 0, flagged
  share 0.000), although its AUC-PR stays near 0.99 at step 16. A model fit on steps 1–14 only (no refit) behaves
  the same way (flags nothing from step 17).
- Consequence: recall-based triggers (OURS-N1) and error-stream detectors (ADWIN) on the frozen threshold could not
  react in this stream, so criterion 1 would fail by construction rather than because of the trigger.
- Three features (f99, f100, f102) change as a near-linear ramp of about +0.065 per step (standardised mean shift
  3.4–3.8 between steps 11–16 and 17–22; the largest shifts in the file). They look like time-related features.
  This was not investigated further, so it is a lead, not a finding.
- RECIPE (budget-based) retrained 17–19 times and reached smoke-run AUC-PR 0.94–0.96 against Static 0.84–0.86 over
  steps 16–42, but this is one seed and not evidence; with the gate failed it is not used.

## What the paper may say
Elliptic was tried as a third stream and fails a pre-declared fitness gate: a static model does not degrade before
the step-43 shutdown, and the frozen-threshold rule flags nothing after step 17. It may not be cited as support for
or against any trigger conclusion. Rival work (Dasari 2026) uses the same kind of gate.

## Not done
No protocol amendment was written; no grid was run. 
## Other candidates considered and not used (Dec 2026)
- BAF (Jesus et al. 2022, arXiv 2211.13358): synthetic (CTGAN-type model trained on one real bank dataset, 1M rows,
  30 features); the generator has no temporal model and `month` was added afterwards (per-month prevalence only);
  only 8 monthly windows (paper: train on the first 6, test on the last 2); the only injected shift is a group
  prevalence/separability gap in Variants IV-V; no separate data licence found. Judged unlikely to pass a
  static-degradation gate and too short for a floor retrain, so it was not downloaded or run. The datasheet was not read.
- Zenodo online-banking set (98 frauds in 30 days): too few frauds. LendingClub: loan default, not fraud.
The paper stays on two streams.
