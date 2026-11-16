# H2 — Simulator-artifact feature ablation (CONFIRMATORY protocol, locked before running)

## Question
Do `hour_of_day` and the destination features (`dest_is_new`, `dest_fanin_count`) carry
PaySim simulator artifacts (fraud is injected uniformly over all hours; fraud destinations
are fresh accounts)?

## Evidence motivating it (raw CSV)
- Hours 0–6 hold 28.7% of fraud vs 1.8% of legit transactions.
- 54.5% of fraudulent TRANSFERs go to a destination seen only once vs 1.5% of legit.

## Setup
Same split, downsampling (all train fraud + 500k legit), RF (300 trees, leaf 20, balanced),
seed 42, as `train_model.py`. Variants: FULL, -hour, -dest, -hour-dest.
Also: per-feature univariate AUC-ROC on the test period (leakage audit table).

## Metrics
Test AUC-PR overall and by type; recall/precision at 0.7; TRANSFER recall.

## Predictions
- Removing `hour_of_day` drops AUC-PR by > 0.05.
- Removing dest_* drops TRANSFER recall well below 1.0.
- Univariate AUC of hour_of_day > 0.7 (an artifact this strong is implausible in real data).
