# H2 — Analysis (completed 2026-11-17)

## Part A — univariate audit (held-out period)
amount==oldbalanceOrg 0.988 (removed) · amount 0.801 · type_TRANSFER 0.707 · hour_of_day 0.682 ·
dest_fanin_count 0.614 · dest_is_new 0.599 · amount_deviation_ratio 0.501 · orig_txn_count 0.500.
Rates: 28.7% of fraud vs 1.8% of legit at 0–6 h; 54.5% vs 1.5% of TRANSFERs to a once-seen recipient.

## Part B — feature ablation (same RF recipe, seed 42, held-out test)

| Variant | AUC-PR | recall@0.7 | precision@0.7 | AUC-PR TRANSFER | recall TRANSFER |
|---|---|---|---|---|---|
| full (11 features) | 0.462 | 0.815 | 0.172 | 0.575 | 1.000 |
| − hour_of_day | **0.185** | 0.724 | 0.171 | 0.227 | 1.000 |
| − dest_* | 0.357 | 0.661 | 0.067 | 0.250 | 0.697 |
| − hour − dest_* | 0.257 | 0.506 | 0.042 | 0.044 | 0.567 |

## Predictions vs outcome (CONFIRMATORY)
1. "Removing hour_of_day drops AUC-PR by > 0.05" — CONFIRMED, by 0.277 (−60%).
2. "Removing dest_* drops TRANSFER recall well below 1.0" — CONFIRMED (0.697).
3. "Univariate AUC of hour_of_day > 0.7" — NOT MET (0.682), but it is the single most useful
   feature in the multivariate model.

## Interpretation
Most of the corrected model's PaySim performance rests on a simulator artifact (fraud is injected
uniformly over the clock while legitimate traffic follows a daily cycle). Absolute PaySim scores in
this and prior work are therefore not evidence of real-world detection ability; only *relative*
comparisons with the model held fixed (H1) are meaningful. EXPLORATORY: the remove-both variant
scoring above remove-hour-only (0.257 vs 0.185) suggests an interaction between the hour and dest
features; not investigated.

## Link to H1b
Because recall depends strongly on hour of day, windows shorter than 24 h compare night against day
and should raise false alarms with *any* recall-based trigger — first smoke-test evidence: OURS with
6 h windows raised 15 false alarms in one 17-day no-drift run.
