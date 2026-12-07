# H10 — Do the trigger findings hold for other model families? (CONFIRMATORY protocol, locked before running)

## Why this experiment
Every result so far (H1–H9) uses one model, a Random Forest. Literature check (Dec 2026): time-split benchmarks
rank gradient boosting well above RF (TabReD average rank: XGBoost 2.9, LightGBM 3.1, CatBoost 3.4, RF 7.8;
FDB: on Sparkov CatBoost 0.995 vs RF 0.929 AUC-ROC, on IEEE-CIS RF = CatBoost = 0.923). A reviewer will ask
whether the trigger ranking and the recipe are a property of RF. H10 swaps the model and keeps everything else.

## Question
Do the H9 conclusions (gate adds ~nothing on gradual drift; floor + all-windows training is what helps;
RECIPE ≈ Periodic-4; Periodic-1 gains most but costs most) hold when the model is LightGBM or XGBoost, and how
does a trigger-free adaptive learner (ARF) compare?

## What changes, what does not
Unchanged from H9: IEEE-CIS stream, weekly windows, 5 seeds (bootstrap per seed, same seeds), label delay
d ∈ {0, 2}, replay buffer, fraud ×6 in retraining data, ≤20k legit per window, trigger parameters, detectors,
floor F = 4, N = all windows, alert budget after the first retrain, metrics, prices.
Changed: only the classifier (base model and every retrain).

## Models (hyperparameters fixed here, not tuned)
| id | spec |
|---|---|
| RF (reference) | H9 results are reused as they are (same seeds, same grid); not re-run |
| LGBM | LightGBM, 200 trees, learning_rate 0.1, num_leaves 31, min_child_samples 20, colsample_bytree 0.5, scale_pos_weight = (#legit/#fraud) of its training set, random_state = seed, n_jobs 2 |
| XGB | XGBoost, tree_method hist, 200 trees, learning_rate 0.1, max_depth 6, colsample_bytree 0.5, scale_pos_weight as above, random_state = seed, n_jobs 2 |
| ARF | River AdaptiveRandomForestClassifier (Gomes 2017), 10 trees, seed = seed, ADWIN defaults, features = the 50 with the highest base-RF importance (fixed from the base model, before the stream), learns online from labelled windows after the label delay. No trigger, no retraining, no replay |

Base model for LGBM and XGB: same rule as the RF (`ieee_data.base_model_and_replay`): fit on weeks 0–6, set the
frozen threshold so that the target recall (same TARGET_RECALL) is met on week 7, refit on weeks 0–7. The stream
starts at week 8. No stream data is used to choose anything. Package versions are pinned in
`requirements-research.txt` at the time of the run.

## Arms (per model, LGBM and XGB)
| arm | trigger | retrain data | threshold |
|---|---|---|---|
| Static | none | – | frozen |
| OURS-N1 | OURS | newest window | frozen (the H5 setting) |
| RECIPE | OURS + floor 4 keeping reference | all | budget after first retrain |
| RECIPE-N1 | as RECIPE | newest window | budget |
| Periodic-4 | schedule | all | budget |
| Periodic-1 | schedule | all | budget |
| ADWIN | River ADWIN on errors | newest window | frozen |

ARF arms: ARF-online, ARF-static (no updates after the base fit, same features).
Runs: 7 arms × 2 models × 5 seeds × 2 delays = 140, plus ARF 2 arms × 5 seeds × 2 = 20 (if feasible, below).

## Metrics
As H9, IEEE-CIS: mean per-window AUC-PR gain over that model's own Static run (paired by seed), retrains,
alarms, floor retrains, recall, flagged share, and cost per stream (100 × missed fraud + 5 × flagged + R ×
retrains, R ∈ {0, 100, 1000, 10000}, headline R = 1000). Also report each model's Static mean AUC-PR so the
reader sees the base-model difference. RF numbers come from `experiments/H9_recipe/results/`.

## Pass criteria (d = 0; each model judged separately; all must hold to claim "family-independent")
1. **Ordering**: gain(Static)=0 < gain(OURS-N1) < gain(Periodic-4) with paired p < 0.05 for both, and
   gain(Periodic-1) > gain(Periodic-4) with p < 0.05.
2. **RECIPE ≈ Periodic-4**: |gain(RECIPE) − gain(Periodic-4)| ≤ 0.005.
3. **Floor and all-windows matter**: gain(RECIPE) − gain(OURS-N1) ≥ +0.015 and gain(RECIPE) − gain(RECIPE-N1) ≥ +0.005
   (RF: +0.0265 and +0.0165).
4. **Few alarms**: RECIPE raises ≤ 1.0 alarms per stream.
If criteria 1–4 hold for LGBM and XGB, the paper may say the conclusions hold for three tree families on IEEE-CIS.
If some fail, the paper reports exactly which, and says the results are model-dependent there.

## Predictions (written before any run)
1. Static AUC-PR is higher for LGBM and XGB than for RF (TabReD).
2. Criteria 1, 2 and 4 hold for both GBDTs. Criterion 3 is the least certain: GBDTs with scale_pos_weight may
   gain less from adding old windows than RF did.
3. The absolute retraining gain (Periodic-1 − Static) is smaller for GBDT than for RF, because the base model is
   stronger. A larger gain would also be reported.
4. ADWIN on errors is not better than OURS-N1 for either model (as with RF).
5. ARF-online has a lower gain than RECIPE at d = 0 (it does not beat the recipe) and a smaller loss than RECIPE
   at d = 2 is possible; no directional claim at d = 2.
6. At d = 2 every gain is lower than at d = 0, for all models.

## ARF feasibility rule (declared in advance)
River learns row by row in Python. Before the grid, time one ARF seed (d = 0). If one run takes more than 2 hours,
ARF is dropped from H10 and the paper says it was not run, with the time; the feature count is not cut further
and the trees are not reduced after the fact.

## Scope and caveats (stated before running)
IEEE-CIS only. PaySim is excluded: its frozen threshold (0.7) has a different derivation, and the abrupt-attack
blind spot is a property of the trigger logic already tested with RF; a PaySim GBDT run would need its own
protocol. IEEE-CIS was reused across H5–H9, so this is not an untouched test set. Hyperparameters are one fixed
choice, not tuned; a tuned GBDT could rank differently. The ×6 fraud oversampling plus scale_pos_weight double
counts imbalance on purpose (the RF has the same with class_weight=balanced). Differences in base-model threshold
behaviour can change the flagged share; flagged share is reported for that reason.

## Checks before the grid (not part of it)
RF through the new model factory must reproduce the H9 RECIPE and Static numbers for seed 0 exactly (guards the
refactor). One single-seed smoke run per new family tests only the code path. Any change found there is written
as an amendment below before the grid starts.

## Amendments
A1 (ARF details, written before the ARF timing run; the protocol left them open). ARF base fit: River learns, row by
row, the H9 replay buffer (all fraud rows of weeks 0-7 + 30,000 random legit rows, seed 42) in a fixed random order
(seed = run seed); the frozen threshold is the same rule as RF (TARGET_RECALL 0.6 on week 7, using an ARF fitted
on weeks 0-6 replay rows only, then refit on weeks 0-7). Features: the 50 with the highest importance in the base RF
(`ieee_base.joblib`), fixed before the stream. Online update: at stream window w it learns the labelled window
w - d: all fraud rows x6 (as the retraining recipe) and <= 20,000 random legit rows, in random order. No trigger,
no replay beyond the base fit. ARF-online is flagged by the alert budget q (the base model's flagged share on the
first stream window) from the second stream window on, like RECIPE; ARF-static uses the frozen threshold like Static.
Bootstrap of windows as the other arms (seed 30,000 + seed). Timing run: ARF-online, seed 0, d = 0, whole stream.

ARF timing (seed 0, d=0, ARF-online, whole stream): 450 s, far under the 2-hour rule, so ARF is run: 2 arms x 5 seeds x 2 delays = 20 runs (`code/run_arf.py --full`).
