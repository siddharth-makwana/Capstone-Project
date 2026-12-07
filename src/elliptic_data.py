"""Elliptic Bitcoin stream (H11): one window = one time step, labelled rows only.
Window index 'week' = time step - 1. Steps 1-15 (week 0-14) = training period, steps 16-49 = stream.
Features: the 165 given features; the time-step column is NOT a feature (protocol amendment A1)."""
import os

import joblib
import numpy as np
import pandas as pd

import models as M

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CACHE = os.path.join(ROOT, "data_cache")
RAW = os.path.join(ROOT, "elliptic")
TRAIN_WEEKS = 15          # steps 1-15
MAIN_LAST_WEEK = 41       # headline range = steps 16-42 (week 15-41)
N_TREES, LEAF = 100, 20
TARGET_RECALL = 0.6


def stream():
    path = os.path.join(CACHE, "elliptic_stream.pkl")
    if os.path.exists(path):
        return pd.read_pickle(path)
    os.makedirs(CACHE, exist_ok=True)
    f = pd.read_csv(os.path.join(RAW, "elliptic_txs_features.csv"), header=None)
    f.columns = ["txId", "step"] + [f"f{i}" for i in range(f.shape[1] - 2)]
    c = pd.read_csv(os.path.join(RAW, "elliptic_txs_classes.csv"))
    c["txId"] = c["txId"].astype("int64")
    df = f.merge(c, on="txId", validate="one_to_one")
    assert len(df) == len(f) == 203_769
    df = df[df["class"].astype(str).isin(["1", "2"])].copy()
    df["isFraud"] = (df["class"].astype(str) == "1").astype(np.int8)
    df["week"] = (df.step - 1).astype(np.int16)
    feats = [x for x in df.columns if x.startswith("f")]
    assert len(feats) == 165
    df[feats] = df[feats].astype(np.float32)
    df = df.sort_values(["week", "txId"], kind="stable").reset_index(drop=True)
    df = df.drop(columns=["txId", "step", "class"])
    assert int(df.isFraud.sum()) == 4545 and len(df) == 4545 + 42019
    df.to_pickle(path)
    return df


def features(df):
    return [c for c in df.columns if c not in ("isFraud", "week", "p_base")]


def base_model_and_replay(seed=42, family="rf"):
    path = os.path.join(CACHE, f"elliptic_base_{family}.joblib")
    df = stream()
    feats = features(df)
    train = df[df.week < TRAIN_WEEKS]
    if os.path.exists(path):
        model, threshold = joblib.load(path)
    else:
        fit, val = train[train.week < TRAIN_WEEKS - 1], train[train.week == TRAIN_WEEKS - 1]
        m = M.make_model(family, seed, -1, N_TREES, LEAF, fit.isFraud).fit(fit[feats], fit.isFraud)
        pv = m.predict_proba(val[feats])[:, 1]
        fs = np.sort(pv[val.isFraud.values == 1])
        threshold = float(fs[int(len(fs) * (1 - TARGET_RECALL))])
        model = M.make_model(family, seed, -1, N_TREES, LEAF, train.isFraud).fit(train[feats], train.isFraud)
        joblib.dump((model, threshold), path)
    return model, threshold, train          # replay = all labelled training rows


if __name__ == "__main__":
    df = stream()
    print(df.shape)
    print(df.groupby("week").agg(n=("isFraud", "size"), ill=("isFraud", "sum")).T.to_string())
