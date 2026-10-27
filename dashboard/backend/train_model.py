"""
Phase 5 (v5) — trains the DriftSentry base model on leakage-free features.

Reads the raw PaySim CSV, builds features with features.py, splits chronologically
(first 80% train, last 20% test — same split as every earlier phase), picks
min_samples_leaf on a validation slice (last 20% of the train period, never the
test set), refits, evaluates on test, and writes into MODEL_BASE_PATH:

  model_v5_honest.pkl        the model served by the backend
  model_v5_config.json       features, threshold, test metrics (read by /metrics)
  replay_buffer_v5.csv.gz    train-period sample used when the live loop retrains
  stream_sample_v5.csv.gz    held-out test-period sample replayed by the live simulator

Run from dashboard/backend with the venv active:
    python train_model.py
"""
import json
import os
import time

import joblib
import numpy as np
import pandas as pd
import sklearn
from dotenv import load_dotenv
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score

from features import FEATURES, engineer_paysim_features

load_dotenv()
BASE = os.getenv("MODEL_BASE_PATH", os.path.join(os.path.dirname(__file__), "..", ".."))
RAW_CSV = os.path.join(BASE, "PS_20174392719_1491204439457_log.csv")

SEED = 42
LEGIT_TRAIN_SAMPLE = 500_000   # negative downsampling: all train fraud + this many legit rows
THRESHOLDS = [0.5, 0.7, 0.9]
OPERATING_THRESHOLD = 0.7


def downsample(df, n_legit, seed=SEED):
    legit = df[df["isFraud"] == 0]
    return pd.concat([df[df["isFraud"] == 1], legit.sample(n=min(n_legit, len(legit)), random_state=seed)])


def make_model(min_samples_leaf):
    return RandomForestClassifier(
        n_estimators=300, min_samples_leaf=min_samples_leaf, max_features="sqrt",
        class_weight="balanced", n_jobs=-1, random_state=SEED,
    )


def evaluate(y, p, types):
    out = {"auc_pr": round(float(average_precision_score(y, p)), 4), "auc_pr_by_type": {}}
    for t in ("TRANSFER", "CASH_OUT"):
        mask = types == t
        out["auc_pr_by_type"][t] = round(float(average_precision_score(y[mask], p[mask])), 4)
    for th in THRESHOLDS:
        pred = (p >= th).astype(int)
        out[f"threshold_{th}"] = {
            "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y, pred)), 4),
            "f1": round(float(f1_score(y, pred)), 4),
            "recall_by_type": {
                t: round(float(pred[(types == t) & (y == 1)].mean()), 4) for t in ("TRANSFER", "CASH_OUT")
            },
        }
    return out


def main():
    t0 = time.time()
    print(f"Reading {RAW_CSV} ...")
    df = engineer_paysim_features(pd.read_csv(RAW_CSV))
    print(f"Features built: {len(df):,} rows in {time.time() - t0:.0f}s")

    split = int(len(df) * 0.8)
    train, test = df.iloc[:split], df.iloc[split:]
    val_split = int(len(train) * 0.8)
    fit_part, val_part = train.iloc[:val_split], train.iloc[val_split:]

    # --- choose min_samples_leaf on validation (test set untouched) ---
    fit_s = downsample(fit_part, LEGIT_TRAIN_SAMPLE)
    best_leaf, best_ap = None, -1
    for leaf in (5, 20, 50):
        m = make_model(leaf).fit(fit_s[FEATURES], fit_s["isFraud"])
        ap = average_precision_score(val_part["isFraud"], m.predict_proba(val_part[FEATURES])[:, 1])
        print(f"  validation AUC-PR, min_samples_leaf={leaf}: {ap:.4f}")
        if ap > best_ap:
            best_leaf, best_ap = leaf, ap
    print(f"Chosen min_samples_leaf={best_leaf}")

    # --- final fit on the whole train period, evaluate once on test ---
    train_s = downsample(train, LEGIT_TRAIN_SAMPLE)
    model = make_model(best_leaf).fit(train_s[FEATURES], train_s["isFraud"])
    probs = model.predict_proba(test[FEATURES])[:, 1]
    metrics = evaluate(test["isFraud"].values, probs, test["txn_type"].values)
    print(json.dumps(metrics, indent=2))

    joblib.dump(model, os.path.join(BASE, "model_v5_honest.pkl"), compress=3)

    config = {
        "model_version": "v5_honest",
        "model_file": "model_v5_honest.pkl",
        "model_type": "RandomForestClassifier",
        "sklearn_version": sklearn.__version__,
        "features": FEATURES,
        "excluded_leaky_features": [
            "oldbalanceOrg", "newbalanceOrig", "errorBalanceOrig",
            "oldbalanceDest", "newbalanceDest", "errorBalanceDest",
        ],
        "operating_threshold": OPERATING_THRESHOLD,
        "hyperparameters": {"n_estimators": 300, "min_samples_leaf": best_leaf, "max_features": "sqrt",
                            "class_weight": "balanced"},
        "training": {"split": "chronological 80/20", "train_rows_used": int(len(train_s)),
                     "train_fraud_rows": int(train_s["isFraud"].sum()), "legit_downsampled_to": LEGIT_TRAIN_SAMPLE},
        "test_rows": int(len(test)),
        "test_fraud_rows": int(test["isFraud"].sum()),
        "test_metrics": metrics,
    }
    with open(os.path.join(BASE, "model_v5_config.json"), "w") as f:
        json.dump(config, f, indent=2)

    keep = FEATURES + ["isFraud", "txn_type"]
    replay = downsample(train, 100_000)[keep]
    replay.to_csv(os.path.join(BASE, "replay_buffer_v5.csv.gz"), index=False)

    rng = np.random.RandomState(SEED)
    stream = pd.concat([test[test["isFraud"] == 1],
                        test[test["isFraud"] == 0].sample(n=60_000, random_state=rng)])[keep]
    stream.to_csv(os.path.join(BASE, "stream_sample_v5.csv.gz"), index=False)

    print(f"\nSaved model_v5_honest.pkl, model_v5_config.json, replay buffer ({len(replay):,} rows), "
          f"stream sample ({len(stream):,} rows) in {time.time() - t0:.0f}s total")


if __name__ == "__main__":
    main()
