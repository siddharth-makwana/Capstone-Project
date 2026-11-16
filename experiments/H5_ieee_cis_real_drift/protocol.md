# H5 — Real chronological drift on IEEE-CIS (CONFIRMATORY protocol, locked before running)

## Question
On a real card-not-present fraud stream with genuine (unlabelled-onset) drift, does a
detector-triggered retrain loop reach the prequential performance of frequent periodic
retraining with fewer retrains, and how do triggers compare?

## Data
IEEE-CIS `train_transaction.csv` (590,540 txns, 3.5% fraud, ~182 days by TransactionDT).
Windows = 7 days. Base model trained on weeks 0–7 (first 8 weeks); stream = remaining weeks.
Features: TransactionAmt, ProductCD, card1–6, addr1–2, dist1, P/R_emaildomain, C1–14,
D1–15, M1–9 and V1–339 — all numeric with NaN→-999, categoricals label-encoded on the
training period (unseen → -1). No identity table (keeps the pipeline simple; noted).

## Model and loop
Same RF recipe (300 trees, leaf 20, sqrt, balanced), threshold chosen on the last training
week to give recall ≈ 0.6, then frozen. Replay = all train-period fraud + 50k legit.
Retrain on replay + newest labelled week (fraud ×5, ≤20k legit). Label delay d ∈ {0, 1, 2} weeks.
Bootstrap per window for 10 seeds.

## Triggers
Static, Periodic-1/2/4, OURS, OURS-z-only, DROP-only, DDM, ADWIN, DDM-fraud, ADWIN-fraud,
STEPD-fraud, KS-scores.

## Metrics
Mean prequential AUC-PR, recall and precision over stream weeks; #retrains; AUC-PR per retrain
(cost-effectiveness).

## Predictions
1. Static model degrades over time (AUC-PR trend negative) — real drift exists.
2. Periodic-1 is the best AUC-PR; OURS within 0.02 AUC-PR of it with ≤ 1/2 the retrains.
3. Overall-error detectors (DDM, ADWIN) fire often (prior and volume variation) → many retrains.
4. With d = 2 weeks, all label-based triggers lose more than periodic does.
