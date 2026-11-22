"""IEEE-CIS transaction stream: weekly windows, base model on the first 8 weeks.

Cached to data_cache/ieee_*.pkl. Categorical columns are label-encoded using the categories
seen in the training period only (unseen -> -1), numeric NaN -> -999.
"""
import os

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CACHE = os.path.join(ROOT, "data_cache")
ZIP = os.path.join(ROOT, "train_transaction.csv.zip")
CATS = ["ProductCD", "card4", "card6", "P_emaildomain", "R_emaildomain"] + [f"M{i}" for i in range(1, 10)]
TRAIN_WEEKS = 8
N_TREES = 100          # 390-wide data: 100 trees keeps a retrain ~10 s (stated in the paper)
LEAF = 20
REPLAY_LEGIT = 30_000
TARGET_RECALL = 0.6


def stream():
    path = os.path.join(CACHE, "ieee_stream.pkl")
    if os.path.exists(path):
        return pd.read_pickle(path)
    os.makedirs(CACHE, exist_ok=True)
    df = pd.read_csv(ZIP)
    df["week"] = (df.TransactionDT - df.TransactionDT.min()) // (7 * 86400)
    df = df.sort_values("TransactionDT", kind="stable").reset_index(drop=True)
    train = df.week < TRAIN_WEEKS
    # drop V columns that are mostly missing in the training period (noise + memory)
    vcols = [c for c in df.columns if c.startswith("V")]
    keep_v = [c for c in vcols if df.loc[train, c].isna().mean() < 0.25]
    for c in CATS:
        cats = pd.Index(df.loc[train, c].dropna().unique())
        df[c] = cats.get_indexer(df[c]).astype(np.int32)       # NaN / unseen -> -1
    drop = ["TransactionID", "TransactionDT"] + [c for c in vcols if c not in keep_v]
    df = df.drop(columns=drop)
    feats = [c for c in df.columns if c not in ("isFraud", "week")]
    df[feats] = df[feats].fillna(-999).astype(np.float32)
    df.to_pickle(path)
    return df


def days():
    """Day index (0 = first day) of every row of stream(), in the same order. Cached to data_cache/ieee_days.npy."""
    path = os.path.join(CACHE, "ieee_days.npy")
    if os.path.exists(path):
        return np.load(path)
    dt = pd.read_csv(ZIP, usecols=["TransactionDT"]).TransactionDT.values
    d = ((dt - dt.min()) // 86400)[np.argsort(dt, kind="stable")]       # same stable sort as stream()
    np.save(path, d)
    return d


def features(df):
    return [c for c in df.columns if c not in ("isFraud", "week", "p_base")]


def base_model_and_replay(seed=42):
    path = os.path.join(CACHE, "ieee_base.joblib")
    df = stream()
    feats = features(df)
    train = df[df.week < TRAIN_WEEKS]
    if os.path.exists(path):
        model, threshold = joblib.load(path)
    else:
        fit = train[train.week < TRAIN_WEEKS - 1]
        val = train[train.week == TRAIN_WEEKS - 1]
        m = RandomForestClassifier(n_estimators=N_TREES, min_samples_leaf=LEAF, max_features="sqrt",
                                   class_weight="balanced", n_jobs=-1, random_state=seed)
        m.fit(fit[feats], fit.isFraud)
        pv = m.predict_proba(val[feats])[:, 1]
        fraud_scores = np.sort(pv[val.isFraud.values == 1])
        threshold = float(fraud_scores[int(len(fraud_scores) * (1 - TARGET_RECALL))])
        model = RandomForestClassifier(n_estimators=N_TREES, min_samples_leaf=LEAF, max_features="sqrt",
                                       class_weight="balanced", n_jobs=-1, random_state=seed)
        model.fit(train[feats], train.isFraud)
        joblib.dump((model, threshold), path)
    replay = pd.concat([train[train.isFraud == 1],
                        train[train.isFraud == 0].sample(n=REPLAY_LEGIT, random_state=seed)])
    return model, threshold, replay


if __name__ == "__main__":
    import time
    t = time.time()
    df = stream()
    print(df.shape, f"{time.time() - t:.0f}s")
    print(df.groupby("week").agg(n=("isFraud", "size"), fraud_rate=("isFraud", "mean")).T.round(4))
    m, thr, rep = base_model_and_replay()
    print("threshold", thr, "replay", rep.shape, f"{time.time() - t:.0f}s")
