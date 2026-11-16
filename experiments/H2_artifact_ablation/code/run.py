"""H2: leakage/artifact audit + feature-ablation retrains on PaySim.

Part A (cheap): univariate AUC-ROC of every feature (and the removed balance columns) on the
held-out period, plus fraud vs legit rates for the suspected artifacts.
Part B (--train): retrain the v5 RF recipe with feature groups removed; test AUC-PR, recall.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import paysim_data as PD  # noqa: E402
from paysim_data import FEATURES  # noqa: E402

RES = os.path.join(os.path.dirname(__file__), "..", "results")
VARIANTS = {
    "full": FEATURES,
    "minus_hour": [f for f in FEATURES if f != "hour_of_day"],
    "minus_dest": [f for f in FEATURES if f not in ("dest_is_new", "dest_fanin_count")],
    "minus_hour_dest": [f for f in FEATURES if f not in ("hour_of_day", "dest_is_new", "dest_fanin_count")],
}


def audit():
    raw = pd.read_csv(PD.RAW)
    split = int(len(raw) * 0.8)
    feats = PD.featurized_full()
    test = feats.iloc[split:]
    rows = []
    for f in FEATURES:
        auc = roc_auc_score(test.isFraud, test[f])
        rows.append({"feature": f, "kind": "kept", "auc_roc": max(auc, 1 - auc)})
    rt = raw.sort_values("step", kind="stable").iloc[split:]
    for f in ["oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]:
        auc = roc_auc_score(rt.isFraud, rt[f])
        rows.append({"feature": f, "kind": "removed", "auc_roc": max(auc, 1 - auc)})
    eq = (rt.amount == rt.oldbalanceOrg).astype(int)
    rows.append({"feature": "amount==oldbalanceOrg", "kind": "removed",
                 "auc_roc": roc_auc_score(rt.isFraud, eq)})
    pd.DataFrame(rows).sort_values("auc_roc", ascending=False).to_csv(os.path.join(RES, "univariate_auc.csv"), index=False)

    # artifact rates on the whole dataset
    raw["hour"] = raw.step % 24
    night = raw.hour.between(0, 6)
    cnt = raw.groupby("nameDest").size()
    tr = raw[raw.type == "TRANSFER"]
    once = tr.nameDest.map(cnt) == 1
    by_hour = raw.groupby("hour").isFraud.mean()
    day = (raw.step - 1) // 24
    per_day = raw.groupby(day).agg(n=("isFraud", "size"), fraud=("isFraud", "sum"))
    rates = {
        "night_share_legit": float(night[raw.isFraud == 0].mean()),
        "night_share_fraud": float(night[raw.isFraud == 1].mean()),
        "fraud_rate_by_hour_min": float(by_hour.min()), "fraud_rate_by_hour_max": float(by_hour.max()),
        "transfer_dest_seen_once_legit": float(once[tr.isFraud == 0].mean()),
        "transfer_dest_seen_once_fraud": float(once[tr.isFraud == 1].mean()),
        "amount_eq_oldbalanceOrg_fraud": float((raw.amount == raw.oldbalanceOrg)[raw.isFraud == 1].mean()),
        "amount_eq_oldbalanceOrg_legit": float((raw.amount == raw.oldbalanceOrg)[raw.isFraud == 0].mean()),
        "fraud_per_day_mean": float(per_day.fraud.mean()), "fraud_per_day_std": float(per_day.fraud.std()),
        "legit_per_day_min": int((per_day.n - per_day.fraud).min()),
        "legit_per_day_max": int((per_day.n - per_day.fraud).max()),
    }
    per_day.to_csv(os.path.join(RES, "per_day_volume.csv"))
    with open(os.path.join(RES, "artifact_rates.json"), "w") as f:
        json.dump(rates, f, indent=2)
    print(json.dumps(rates, indent=2))
    print(pd.read_csv(os.path.join(RES, "univariate_auc.csv")).round(3).to_string(index=False))


def train_variants(n_jobs):
    df = PD.featurized_full()
    split = int(len(df) * 0.8)
    train, test = df.iloc[:split], df.iloc[split:]
    tr = pd.concat([train[train.isFraud == 1], train[train.isFraud == 0].sample(n=500_000, random_state=42)])
    out = []
    for name, feats in VARIANTS.items():
        m = RandomForestClassifier(n_estimators=300, min_samples_leaf=20, max_features="sqrt",
                                   class_weight="balanced", n_jobs=n_jobs, random_state=42)
        m.fit(tr[feats], tr.isFraud)
        p = m.predict_proba(test[feats])[:, 1]
        r = {"variant": name, "n_features": len(feats), "auc_pr": average_precision_score(test.isFraud, p)}
        pred = p >= 0.7
        y = test.isFraud.values == 1
        r["recall@0.7"] = (pred & y).sum() / y.sum()
        r["precision@0.7"] = (pred & y).sum() / max(pred.sum(), 1)
        for t in ("TRANSFER", "CASH_OUT"):
            mask = (test.txn_type == t).values
            r[f"auc_pr_{t}"] = average_precision_score(y[mask], p[mask])
            r[f"recall@0.7_{t}"] = (pred & y & mask).sum() / (y & mask).sum()
        out.append(r)
        print(r, flush=True)
    pd.DataFrame(out).to_csv(os.path.join(RES, "ablation.csv"), index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--n-jobs", type=int, default=-1)
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    if a.train:
        train_variants(a.n_jobs)
    else:
        audit()
