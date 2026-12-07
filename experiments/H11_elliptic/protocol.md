# H11 — A third stream: Elliptic Bitcoin (CONFIRMATORY protocol, locked before any model is run)

## Why this experiment
The paper rests on two streams: PaySim (simulated, abrupt injected drift) and IEEE-CIS (real, gradual drift,
reused in H5–H9). A reviewer will ask for a third, independent, real stream. After a search (Dec 2026) the only
public, real, time-ordered, labelled stream with enough windows is the Elliptic Bitcoin transaction dataset
(Weber et al. 2019): 49 time steps about two weeks apart. It is anti-money-laundering (illicit vs licit
Bitcoin transactions), not card fraud; the paper must say so. Rival work (Dasari 2026, arXiv 2608.19488)
rejects datasets that fail a fitness check (shift must degrade a static model), so H11 declares the same kind of
gate below, before running.

## Data (fixed here)
- Source: Hugging Face mirror `yhoma/elliptic-bitcoin-dataset` (files `elliptic_txs_classes.csv`,
  `elliptic_txs_features.csv`). SHA-256 of the files used is recorded in `data/raw_data_checksums.csv` when the
  features file is downloaded. Hashes already taken: classes.csv 93e2e7b2…9493; (txId, time step) extract
  730b2441…2e. Label counts match the published ones (4,545 illicit, 42,019 licit, 157,205 unknown; 203,769 rows).
- Only labelled rows are used (class 1 = illicit = positive, class 2 = licit). The 77% unknown rows are dropped
  everywhere (training, retraining, evaluation). 165 given features (time-step column excluded, see A1), used as they are; no graph or
  engineered features beyond those in the file.
- Window = one time step. Steps 1–15 form the training period (as the 8 training weeks on IEEE-CIS). Steps 16–49
  are the stream (34 windows).
- Illicit counts per step (from the labels, before any run): steps 16–42 have 24–342 illicit each; "thin" windows
  (< 30 illicit) in the stream are 27 (24), 33 (23), 43 (24), 44 (24), 45 (5), 46 (2), 47 (22).
  Steps 43–49 are the "tail": 24, 24, 5, 2, 22, 36, 56 illicit.

## Primary analysis range and tail (declared now)
All headline numbers use the **main stream = steps 16–42 (27 windows)**. Steps 43–49 are reported separately as
the "tail" and never mixed into a headline number, because most tail windows have too few illicit transactions
to measure recall. The trigger runs over all 34 windows unchanged (its code is not modified).

## Fitness gate (Dasari-style; evaluated first on the Static arm, any model)
The stream is used as evidence about retraining only if, for the Static arm of RF, the mean per-window AUC-PR in
steps 36–42 is at least 0.05 lower than in steps 16–25 (mean over 5 seeds). If the gate fails, H11 is reported as
"Elliptic is not a suitable retraining testbed" and its results are not used as support for any claim.

## What changes from H9/H10
Same loop, triggers, replay buffer (all labelled training rows), fraud ×6 in retraining data, ≤20k legit per
window (never binding here), label delay in windows, bootstrap per seed (5 seeds), bootstrap of labelled rows of
each window, paired gain over Static, and cost model (100 / 5 / R, R = 1000 headline; prices unchanged).
Changed: window length (two weeks), label delay d ∈ {0, 1} windows, and the floor F = 2 windows (about four
weeks, matching IEEE-CIS F = 4 weeks). Threshold rule as H10: fit on steps 1–14, set the frozen threshold at
the same TARGET_RECALL on step 15, refit on steps 1–15. Alert budget q = share flagged by the base model at the
frozen threshold on step 16 (first stream window), applied after the first retrain.

## Models and arms
Models: RF (100 trees, min_samples_leaf 20, balanced, as IEEE-CIS), LGBM and XGB with the H10 hyperparameters.
Arms per model: Static, OURS-N1, RECIPE (floor 2, N = all, budget), RECIPE-N1, Periodic-2 (all, budget),
Periodic-1 (all, budget), ADWIN (errors, newest window). 7 arms × 3 models × 5 seeds × 2 delays = 210 runs.
ARF is not run on Elliptic (decided by H10's feasibility rule; 166 features and about 1k rows per window make it
cheap, so it is run here only if H10's ARF is run).

## Pass criteria (d = 0, main stream; each model judged separately)
Same as H10, with Periodic-2 in place of Periodic-4:
1. Static = 0 < OURS-N1 < Periodic-2, paired p < 0.05; Periodic-1 > Periodic-2, p < 0.05.
2. |gain(RECIPE) − gain(Periodic-2)| ≤ 0.005.
3. gain(RECIPE) − gain(OURS-N1) ≥ +0.015 and gain(RECIPE) − gain(RECIPE-N1) ≥ +0.005.
4. RECIPE raises ≤ 1.0 alarms per stream (main stream).
If the fitness gate passes and 1–4 hold for all three models, the paper may say the conclusions hold on a
third, real stream and three model families. Any failure is reported with the number.

## Predictions (written before any run)
1. The fitness gate passes (Elliptic has a documented late shift).
2. Static AUC-PR is high for all models early in the stream (RF is the published best on Elliptic).
3. Criteria 1 and 4 hold for all models; criteria 2 and 3 are uncertain: with about 100 illicit per window the
   z-test is weak, so OURS may raise few alarms and sit close to Static (as on IEEE-CIS, OURS-N1 gains little).
4. Periodic-1 has the largest gain and the highest cost at R = 1000.
5. At d = 1 gains are lower than at d = 0.
6. In the tail (steps 43–49) every arm's AUC-PR is low and arm differences are within noise; nothing is claimed
   from the tail.

## Caveats (stated before running)
Bitcoin illicit transactions are not card fraud. The mirror is not the original distribution (counts match the
published ones). Time steps are anonymised; "two weeks" is from the dataset description. Features include
neighbourhood aggregates provided by the authors; no graph operations are added. Step 43 as a shift point is
from secondary sources. The model hyperparameters, F, q and prices are set a priori, not tuned. Seeds are
bootstrap resamples of one period, so they measure sampling noise only.

## Checks before the grid (not part of it)
RF on this stream must produce a Static run whose weekly AUC-PR is computed with the same function as H5.
Single-seed smoke run per model tests only the code path. Changes found there are written as amendments below
before the grid starts.

## Amendments
A1 (before any run; found when the features file was downloaded). The file has 167 columns: txId, time step, and
165 features, not 166 features. The time-step column is excluded from the model inputs (it is the window index; using
it would let a model read the clock). Models use the 165 anonymised features. Features file: 689,683,771 bytes,
SHA-256 fd7f8357…00ff0 (recorded in `data/raw_data_checksums.csv`, with classes.csv). Row count 203,769 matches.
