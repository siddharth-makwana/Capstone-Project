"""
Single source of truth for DriftSentry feature engineering.

Used by the offline pipeline (train_model.py, offline_drift_experiment.py) AND the
live backend (model_state.py, main.py, simulator.py), so a feature is computed the
same way at training time and at serving time.

Deliberately EXCLUDED (PaySim simulator artifacts, not real fraud behaviour):
  - oldbalanceOrg / newbalanceOrig / errorBalanceOrig  (excluded since v2)
  - oldbalanceDest / newbalanceDest / errorBalanceDest (excluded since v5): in PaySim,
    99.3% of fraudulent TRANSFERs have a recipient balance of 0 -> 0 and 0.0% of
    legitimate TRANSFERs do, so these columns act as a hidden fraud label for TRANSFER.
"""
from datetime import datetime

import numpy as np
import pandas as pd

TRANSACTION_TYPES = ["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]

FEATURES = [
    "amount",
    "type_CASH_IN",
    "type_CASH_OUT",
    "type_DEBIT",
    "type_PAYMENT",
    "type_TRANSFER",
    "orig_txn_count",
    "amount_deviation_ratio",
    "dest_fanin_count",
    "dest_is_new",
    "hour_of_day",
]


def engineer_paysim_features(raw: pd.DataFrame) -> pd.DataFrame:
    """Adds FEATURES to a raw PaySim frame. Every behavioural feature only looks at
    PAST transactions (cumulative counts in time order), so nothing leaks from the future."""
    df = raw.sort_values("step", kind="stable").reset_index(drop=True)

    df["orig_txn_count"] = df.groupby("nameOrig").cumcount() + 1
    prior_sum = df.groupby("nameOrig")["amount"].cumsum() - df["amount"]
    prior_n = df["orig_txn_count"] - 1
    prior_avg = prior_sum / prior_n.replace(0, np.nan)
    # No history -> exactly 1.0, which is also what the live backend sends for a first transaction
    df["amount_deviation_ratio"] = (df["amount"] / (prior_avg + 1)).fillna(1.0)

    is_new_sender_for_dest = ~df.duplicated(subset=["nameDest", "nameOrig"], keep="first")
    df["dest_fanin_count"] = is_new_sender_for_dest.groupby(df["nameDest"]).cumsum().astype(int)
    df["dest_is_new"] = (df.groupby("nameDest").cumcount() == 0).astype(int)

    df["hour_of_day"] = (df["step"] % 24).astype(int)   # 1 PaySim step = 1 hour

    df["txn_type"] = df["type"]
    for t in TRANSACTION_TYPES:
        df[f"type_{t}"] = (df["type"] == t).astype(int)
    return df


def build_feature_row(amount, txn_type, old_balance_dest, new_balance_dest,
                      orig_txn_count, amount_deviation_ratio, dest_fanin_count, dest_is_new,
                      hour_of_day=None):
    """Single-transaction feature dict for live scoring. Contains every model feature
    plus errorBalanceDest, which is only logged (not used by the v5 model).
    hour_of_day defaults to the server's current local hour."""
    if hour_of_day is None:
        hour_of_day = datetime.now().hour
    row = {
        "amount": amount,
        "orig_txn_count": orig_txn_count,
        "amount_deviation_ratio": amount_deviation_ratio,
        "dest_fanin_count": dest_fanin_count,
        "dest_is_new": int(dest_is_new),
        "hour_of_day": int(hour_of_day),
        "errorBalanceDest": old_balance_dest + amount - new_balance_dest,
    }
    for t in TRANSACTION_TYPES:
        row[f"type_{t}"] = 1 if txn_type == t else 0
    return row
