"""
Phases 6-8 (v5) — streaming simulation, drift detection and automatic retraining on the
REAL held-out PaySim period (last 20%), one window per simulated day (24 steps).

Two runs:
  1. Real stream only, static v5 model   -> streaming_simulation_results.csv
     Checks the detector does NOT raise false alarms on genuine traffic.
  2. Real stream + injected new scams, closed loop (detect -> retrain -> hot-swap)
     -> drift_detection_results.csv, retrain_log.csv
     The same windows are also scored by the never-retrained model for comparison.

Every retrain is validated prequentially: the old and the new model are both scored on the
NEXT window, which neither has trained on.

Outputs go to MODEL_BASE_PATH and are what seed_data.py uploads to Supabase.
Run from dashboard/backend (after train_model.py):
    python offline_drift_experiment.py
"""
import json
import os
import time

import joblib
import numpy as np
import pandas as pd
from dotenv import load_dotenv

import drift
import scam_patterns
from features import FEATURES, engineer_paysim_features

load_dotenv()
BASE = os.getenv("MODEL_BASE_PATH", os.path.join(os.path.dirname(__file__), "..", ".."))

# day (window) from which each new scam starts appearing, and how many per day
INJECT_FROM = {"small_transfer_ring": 20, "fake_merchant_billing": 25}
INJECTED_PER_WINDOW = 200
RETRAIN_LEGIT_SAMPLE = 20_000
SEED = 42


def score(model, df, threshold):
    pred = model.predict_proba(df[FEATURES])[:, 1] >= threshold
    y = df["isFraud"].values == 1
    tp, n_fraud, flagged = int((pred & y).sum()), int(y.sum()), int(pred.sum())
    return {
        "tp": tp, "n_fraud": n_fraud,
        "recall": tp / n_fraud if n_fraud else None,
        "precision": tp / flagged if flagged else None,
    }


def main():
    t0 = time.time()
    with open(os.path.join(BASE, "model_v5_config.json")) as f:
        cfg = json.load(f)
    threshold = cfg["operating_threshold"]
    leaf = cfg["hyperparameters"]["min_samples_leaf"]
    base_model = joblib.load(os.path.join(BASE, cfg["model_file"]))
    replay = pd.read_csv(os.path.join(BASE, "replay_buffer_v5.csv.gz"))

    df = engineer_paysim_features(pd.read_csv(os.path.join(BASE, "PS_20174392719_1491204439457_log.csv")))
    test = df.iloc[int(len(df) * 0.8):].copy()
    test["window_id"] = test["step"] // 24
    cols = FEATURES + ["txn_type", "isFraud"]
    windows = [(w, g[cols]) for w, g in test.groupby("window_id")]
    print(f"Test period: {len(test):,} rows, windows {windows[0][0]}-{windows[-1][0]} ({time.time() - t0:.0f}s)")

    # ---------------- Run 1: real stream, static model ----------------
    real_rows, history = [], []
    for w, win in windows:
        s = score(base_model, win, threshold)
        d = drift.check_drift(history, s["tp"], s["n_fraud"])
        history.append((s["tp"], s["n_fraud"]))
        real_rows.append({"window_id": w, "n_transactions": len(win), "n_fraud": s["n_fraud"],
                          "recall": s["recall"], "precision": s["precision"],
                          "rolling_avg_recall": d["reference_recall"], "recall_drop": d["recall_drop"],
                          "z_score": d["z"], "drift_detected": d["drift_detected"]})
    real_df = pd.DataFrame(real_rows)
    real_df.to_csv(os.path.join(BASE, "streaming_simulation_results.csv"), index=False)
    print(f"\nRun 1 (real stream, no injection): {int(real_df.drift_detected.sum())} drift alerts "
          f"over {len(real_df)} windows")
    print(real_df[["window_id", "n_fraud", "recall", "precision", "drift_detected"]].round(3).to_string(index=False))

    # ---------------- Run 2: real stream + injected scams, closed loop ----------------
    rng = np.random.default_rng(SEED)
    current, version, history = base_model, cfg["model_version"], []
    pending = None          # (trained_on_window, old_model, train_seconds, training_rows) awaiting validation
    loop_rows, retrain_rows = [], []
    for w, real_win in windows:
        active = [p for p, start in INJECT_FROM.items() if w >= start]
        win = pd.concat([real_win] + [scam_patterns.generate(p, INJECTED_PER_WINDOW, rng) for p in active],
                        ignore_index=True)

        s = score(current, win, threshold)
        s_static = score(base_model, win, threshold)

        if pending is not None:
            trained_on, old_model, secs, n_rows = pending
            before = score(old_model, win, threshold)
            retrain_rows.append({
                "trained_on_window": trained_on, "tested_on_window": w,
                "recall_before_retrain": before["recall"], "recall_after_retrain": s["recall"],
                "precision_before_retrain": before["precision"], "precision_after_retrain": s["precision"],
                "retrain_time_sec": secs, "training_rows": n_rows,
            })
            pending = None

        d = drift.check_drift(history, s["tp"], s["n_fraud"])
        history.append((s["tp"], s["n_fraud"]))
        loop_rows.append({
            "window_id": w, "n_transactions": len(win), "n_fraud": s["n_fraud"],
            "recall": s["recall"], "precision": s["precision"],
            "rolling_avg_recall": d["reference_recall"], "recall_drop": d["recall_drop"],
            "drift_detected": d["drift_detected"], "z_score": d["z"],
            "static_recall": s_static["recall"], "static_precision": s_static["precision"],
            "model_version": version, "injected_patterns": "+".join(active),
        })

        if d["drift_detected"]:
            t1 = time.time()
            legit = win[win["isFraud"] == 0]
            new_data = pd.concat([win[win["isFraud"] == 1],
                                  legit.sample(n=min(RETRAIN_LEGIT_SAMPLE, len(legit)), random_state=SEED)])
            new_model, n_rows = drift.retrain(replay, new_data, FEATURES, leaf)
            pending = (w, current, round(time.time() - t1, 2), n_rows)
            current, version, history = new_model, f"v5_retrained_w{w}", []
            print(f"  window {w}: drift (recall {s['recall']:.3f} vs ref {d['reference_recall']:.3f}, "
                  f"z={d['z']:.1f}) -> retrained in {time.time() - t1:.1f}s")

    loop_df = pd.DataFrame(loop_rows)
    retrain_df = pd.DataFrame(retrain_rows, columns=[
        "trained_on_window", "tested_on_window", "recall_before_retrain", "recall_after_retrain",
        "precision_before_retrain", "precision_after_retrain", "retrain_time_sec", "training_rows"])
    loop_df.to_csv(os.path.join(BASE, "drift_detection_results.csv"), index=False)
    retrain_df.to_csv(os.path.join(BASE, "retrain_log.csv"), index=False)

    print("\nRun 2 (injected drift, closed loop):")
    print(loop_df[["window_id", "injected_patterns", "n_fraud", "static_recall", "recall", "precision",
                   "drift_detected", "model_version"]].round(3).to_string(index=False))
    print("\nRetrain validation (next unseen window):")
    print(retrain_df.round(3).to_string(index=False))

    _plot(real_df, loop_df)
    print(f"\nDone in {time.time() - t0:.0f}s")


def _plot(real_df, loop_df):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed — skipping plots")
        return

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(real_df.window_id, real_df.recall, marker="o", color="#1a1a1a", label="Recall")
    ax.plot(real_df.window_id, real_df.precision, marker="s", color="#999", label="Precision")
    ax.set(ylim=(0, 1.05), xlabel="Window (day)", ylabel="Score",
           title=f"Real held-out stream, static v5 model — {int(real_df.drift_detected.sum())} drift alerts")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(BASE, "streaming_recall_plot.png"), dpi=120)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(loop_df.window_id, loop_df.static_recall, marker="o", color="#999", linestyle="--",
            label="Static model (never retrained)")
    ax.plot(loop_df.window_id, loop_df.recall, marker="o", color="#1a1a1a", label="DriftSentry (closed loop)")
    alerts = loop_df[loop_df.drift_detected]
    ax.scatter(alerts.window_id, alerts.recall, marker="X", s=140, color="#BB2821", zorder=5,
               label="Drift detected -> retrain")
    for pattern, start in INJECT_FROM.items():
        ax.axvline(start - 0.5, color="#BB2821", alpha=0.35)
        ax.text(start - 0.4, 0.04, scam_patterns.PATTERNS[pattern].split(" (")[0], color="#8f1e19", fontsize=8)
    ax.set(ylim=(0, 1.05), xlabel="Window (day)", ylabel="Recall",
           title="Injected new scams: static model vs self-adapting DriftSentry")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(os.path.join(BASE, "drift_detection_plot.png"), dpi=120)
    plt.close(fig)
    print("Saved streaming_recall_plot.png and drift_detection_plot.png")


if __name__ == "__main__":
    main()
