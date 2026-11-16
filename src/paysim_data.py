"""Load the PaySim held-out stream once, cache features + base-model scores.

Cached to data_cache/ (gitignored). Reuses the production feature code in
dashboard/backend/features.py so experiments and the deployed system match exactly.
"""
import json
import os
import sys

import joblib
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "dashboard", "backend"))
from features import FEATURES, engineer_paysim_features  # noqa: E402

CACHE = os.path.join(ROOT, "data_cache")
RAW = os.path.join(ROOT, "PS_20174392719_1491204439457_log.csv")


def load_config():
    with open(os.path.join(ROOT, "model_v5_config.json")) as f:
        return json.load(f)


def load_base_model():
    return joblib.load(os.path.join(ROOT, load_config()["model_file"]))


def load_replay():
    return pd.read_csv(os.path.join(ROOT, "replay_buffer_v5.csv.gz"))


def featurized_full():
    path = os.path.join(CACHE, "paysim_features.pkl")
    if os.path.exists(path):
        return pd.read_pickle(path)
    os.makedirs(CACHE, exist_ok=True)
    df = engineer_paysim_features(pd.read_csv(RAW))
    keep = FEATURES + ["step", "txn_type", "isFraud"]
    df = df[keep]
    df.to_pickle(path)
    return df


def test_stream():
    """Held-out 20% with window_id (= day) and the base model's fraud probability."""
    path = os.path.join(CACHE, "paysim_test_scored.pkl")
    if os.path.exists(path):
        return pd.read_pickle(path)
    df = featurized_full()
    test = df.iloc[int(len(df) * 0.8):].copy()
    test["window_id"] = (test["step"] // 24).astype(int)
    test["p_base"] = load_base_model().predict_proba(test[FEATURES])[:, 1]
    test.to_pickle(path)
    return test


if __name__ == "__main__":
    t = test_stream()
    print(t.groupby("window_id").agg(n=("isFraud", "size"), fraud=("isFraud", "sum")).T)
