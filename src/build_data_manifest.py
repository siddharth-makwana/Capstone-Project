"""Write the data manifest used by every experiment into data/ (small, committable files).

Raw datasets are NOT copied (size / licence); they are identified by SHA-256 so anyone can check
they hold the same files. Everything derived (splits, windows, injected fraud, feature sets) is
regenerated here from the same code paths the experiments use.

Run from the project root:  .venv-research/bin/python src/build_data_manifest.py
"""
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import drift_injection as DI  # noqa: E402
import ieee_data as ID  # noqa: E402
import paysim_data as PD  # noqa: E402
from paysim_data import FEATURES  # noqa: E402

OUT = os.path.join(ROOT, "data")


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def checksums():
    files = [
        ("PS_20174392719_1491204439457_log.csv", "PaySim (Kaggle: ealaxi/paysim1, Lopez-Rojas et al. 2016)", "raw dataset"),
        ("train_transaction.csv.zip", "IEEE-CIS Fraud Detection (Kaggle competition, Vesta 2019)", "raw dataset"),
        ("train_identity.csv.zip", "IEEE-CIS Fraud Detection (Kaggle competition, Vesta 2019)", "raw dataset (not used)"),
        ("model_v5_honest.pkl", "PaySim base Random Forest (dashboard/backend/train_model.py)", "model"),
        ("model_v5_config.json", "PaySim base model config + test metrics", "model config"),
        ("replay_buffer_v5.csv.gz", "PaySim replay buffer: all train fraud + 100k train legit", "derived data"),
    ]
    rows = []
    for name, source, kind in files:
        p = os.path.join(ROOT, name)
        rows.append({"file": name, "kind": kind, "source": source, "bytes": os.path.getsize(p), "sha256": sha256(p)})
        print("hashed", name, flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "raw_data_checksums.csv"), index=False)


def paysim():
    df = PD.featurized_full()
    split = int(len(df) * 0.8)
    train, test = df.iloc[:split], df.iloc[split:]
    info = {
        "rows_total": len(df), "fraud_total": int(df.isFraud.sum()),
        "split": "chronological 80/20 on rows sorted by step (stable sort)", "split_row_index": split,
        "train_rows": len(train), "train_fraud": int(train.isFraud.sum()),
        "train_step_range": [int(train.step.min()), int(train.step.max())],
        "test_rows": len(test), "test_fraud": int(test.isFraud.sum()),
        "test_step_range": [int(test.step.min()), int(test.step.max())],
        "base_model_training_rows": "all train fraud + 500,000 legit sampled with random_state=42",
        "replay_buffer": "all train fraud + 100,000 train legit (replay_buffer_v5.csv.gz)",
        "retrain_window_sample": "fraud rows of the labelled window x6 (1 + 5 oversampled) + up to 20,000 legit rows",
        "operating_threshold": 0.7,
    }
    with open(os.path.join(OUT, "paysim_split.json"), "w") as f:
        json.dump(info, f, indent=2)

    t = test.assign(window_id=test.step // 24)
    w = t.groupby("window_id").agg(n=("isFraud", "size"), fraud=("isFraud", "sum"),
                                   step_first=("step", "min"), step_last=("step", "max")).reset_index()
    w["legit"] = w.n - w.fraud
    w["fraud_rate"] = (w.fraud / w.n).round(6)
    w.insert(0, "window_hours", 24)
    w.to_csv(os.path.join(OUT, "paysim_test_windows.csv"), index=False)
    return sorted(w.window_id)


def injected(windows):
    """Exactly the injected rows the H1/H3/H6 runner generates (same seeds and RNG streams)."""
    pats, rows = [], []
    for seed in range(10):
        p = DI.draw_pattern(np.random.default_rng(10_000 + seed))
        onset = int(np.random.default_rng(40_000 + seed).integers(18, 25))
        pats.append({"seed": seed, "onset_day": onset, **p})
        for m in (50, 100, 200):
            rng = np.random.default_rng(20_000 + seed)
            for w in windows:
                if w >= onset:
                    g = DI.generate(p, m, rng)
                    g.insert(0, "window_id", w)
                    g.insert(0, "magnitude", m)
                    g.insert(0, "seed", seed)
                    rows.append(g)
    pd.DataFrame(pats).to_csv(os.path.join(OUT, "paysim_injected_patterns.csv"), index=False)
    inj = pd.concat(rows, ignore_index=True)
    inj.to_csv(os.path.join(OUT, "paysim_injected_fraud.csv.gz"), index=False, compression="gzip")
    return len(inj)


def ieee():
    df = ID.stream()
    w = df.groupby("week").agg(n=("isFraud", "size"), fraud=("isFraud", "sum")).reset_index()
    w["fraud_rate"] = (w.fraud / w.n).round(6)
    w["role"] = np.where(w.week < ID.TRAIN_WEEKS - 1, "train (fit)",
                         np.where(w.week == ID.TRAIN_WEEKS - 1, "train (threshold week)", "stream"))
    w.to_csv(os.path.join(OUT, "ieee_weekly_windows.csv"), index=False)
    _, thr, replay = ID.base_model_and_replay()
    raw_cols = pd.read_csv(ID.ZIP, nrows=0).columns
    feats = ID.features(df)
    dropped_v = [c for c in raw_cols if c.startswith("V") and c not in feats]
    return {
        "source_file": "train_transaction.csv (inside train_transaction.csv.zip); identity table not used",
        "rows": len(df), "fraud": int(df.isFraud.sum()), "weeks": int(df.week.nunique()),
        "week_definition": "(TransactionDT - min TransactionDT) // 604800",
        "train_weeks": f"0-{ID.TRAIN_WEEKS - 1} (base model fit on 0-{ID.TRAIN_WEEKS - 2}, threshold set on week {ID.TRAIN_WEEKS - 1})",
        "stream_weeks": f"{ID.TRAIN_WEEKS}-{int(df.week.max())}",
        "threshold": round(float(thr), 6), "threshold_rule": f"recall ~{ID.TARGET_RECALL} on threshold week, then frozen",
        "n_features": len(feats), "categorical_label_encoded": ID.CATS,
        "dropped_V_columns": len(dropped_v), "dropped_V_rule": ">25% missing in training weeks",
        "missing_value_fill": -999, "replay_buffer": f"all train fraud + {ID.REPLAY_LEGIT} train legit",
        "replay_rows": len(replay), "model": f"RandomForest {ID.N_TREES} trees, min_samples_leaf {ID.LEAF}",
        "features": feats,
    }


def registry():
    # Commit ids are those of main after the history was rewritten on 2026-11-23 (Claude co-author trailers removed).
    rows = [
        ("H1", "PaySim", "trigger comparison (18 triggers)", "daily", "0,50,100,200", "0", "10 (0-9)", 720,
         "experiments/H1_detector_comparison/results/h1_*", "a01a871", "ea5272d"),
        ("H2", "PaySim", "leakage audit + feature ablation", "-", "-", "-", "1 (42)", 4,
         "experiments/H2_artifact_ablation/results/", "a01a871", "b6c4b36"),
        ("H5", "IEEE-CIS", "real drift (13 triggers)", "weekly", "-", "0,1,2", "5 (0-4)", 195,
         "experiments/H5_ieee_cis_real_drift/results/h5_*", "a01a871", "9cbfe7d"),
        ("H6", "IEEE-CIS", "gradual-drift fixes (4 variants)", "weekly", "-", "0,1,2", "5 (0-4)", 60,
         "experiments/H6_gradual_drift_fixes/results/h6_ieee_*", "aa28ca1", "1aed2a9"),
        ("H6", "PaySim", "gradual-drift fixes (4 variants)", "daily", "0,50,100,200", "0", "10 (0-9)", 160,
         "experiments/H6_gradual_drift_fixes/results/h6_paysim_*", "aa28ca1", "1aed2a9"),
        ("H7", "IEEE-CIS + PaySim", "retrain on the last N labelled windows (OURS, Periodic, N=2,4,all)", "weekly / daily", "0,50,100,200 (PaySim)", "0,2 (IEEE) / 0 (PaySim)", "5 IEEE (0-4), 10 PaySim (0-9)", 450,
         "experiments/H7_multiwindow_retraining/results/h7_*", "a8a1411", "821d33c"),
        ("H3", "PaySim", "label delay (9 triggers)", "daily", "0,100,200", "1,2,3", "10 (0-9)", 810,
         "experiments/H1_detector_comparison/results/h3_*", "a01a871", "6f39410"),
        ("H1b", "PaySim", "small windows (6 triggers)", "6 h, 2 h", "0,100,200 per day", "0", "10 (0-9)", 360,
         "experiments/H1b_small_windows/results/", "b6c4b36", "c191f4c"),
        ("H8", "IEEE-CIS", "3-day windows (Periodic 1/2/4 + OURS, N=1/all)", "3 days", "-", "0,2,5 windows", "5 (0-4)", 135,
         "experiments/H8_three_day_retraining/results/h8_*", "c191f4c", "c191f4c"),
        ("H9", "IEEE-CIS + PaySim", "the full recipe and one-part-removed arms", "weekly / daily", "0,50,100,200 (PaySim)", "0,2 (IEEE) / 0 (PaySim)", "5 IEEE (0-4), 10 PaySim (0-9)", 360,
         "experiments/H9_recipe/results/h9_*", "432b1bb", "432b1bb"),
    ]
    cols = ["experiment", "dataset", "purpose", "window", "injected_fraud_per_window", "label_delay",
            "seeds", "runs", "results", "protocol_commit", "results_commit"]
    pd.DataFrame(rows, columns=cols).to_csv(os.path.join(OUT, "experiment_registry.csv"), index=False)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    checksums()
    wins = paysim()
    n_inj = injected(wins)
    ieee_info = ieee()
    cfg = PD.load_config()
    with open(os.path.join(OUT, "feature_sets.json"), "w") as f:
        json.dump({"paysim": {"features": FEATURES, "excluded_leaky_features": cfg["excluded_leaky_features"],
                              "hyperparameters": cfg["hyperparameters"]},
                   "ieee_cis": ieee_info}, f, indent=2)
    registry()
    print(f"done: {len(wins)} PaySim windows, {n_inj} injected fraud rows, IEEE {ieee_info['weeks']} weeks")
