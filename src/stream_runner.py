"""Prequential closed-loop stream simulation shared by H1 (detectors), H3 (label delay)
and H4 (forgetting).

At the end of every window w:
  1. window w was scored by the model active during w  (prequential: predict, then learn)
  2. labels of window w-d become available (d = label delay, in windows)
  3. label-based detectors consume labelled windows scored by the *current* model
     label-free / schedule triggers are ticked once per window
  4. on a trigger, retrain on replay buffer + the most recent labelled window, hot-swap,
     and reset the detector
"""
import os
import sys
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score

sys.path.insert(0, os.path.dirname(__file__))
import detectors as D  # noqa: E402
import drift_injection as DI  # noqa: E402
import paysim_data as PD  # noqa: E402
from paysim_data import FEATURES  # noqa: E402

THRESHOLD = 0.7
LEAF = 20
N_TREES = 300
NEW_FRAUD_OVERSAMPLE = 5
RETRAIN_LEGIT = 20_000
REPLAY_LEGIT = 100_000   # replay buffer legit rows (all train fraud always kept)

_STATE = {}


def init_worker(n_jobs=2, window_hours=24):
    """window_hours=24 -> one window per PaySim day (H1/H3). H1b uses 6 and 2."""
    _STATE["test"] = PD.test_stream()
    if window_hours != 24:
        _STATE["test"]["window_id"] = (_STATE["test"]["step"] // window_hours).astype(int)
    _STATE["window_hours"] = window_hours
    _STATE["base"] = PD.load_base_model()
    _STATE["replay"] = PD.load_replay()
    _STATE["n_jobs"] = n_jobs
    _STATE["windows"] = sorted(_STATE["test"]["window_id"].unique())
    _STATE["idx"] = {w: np.flatnonzero(_STATE["test"]["window_id"].values == w) for w in _STATE["windows"]}


def _retrain(labelled_window, seed, replay_legit=REPLAY_LEGIT, oversample=NEW_FRAUD_OVERSAMPLE):
    replay = _STATE["replay"]
    if replay_legit < (replay["isFraud"] == 0).sum():
        replay = pd.concat([replay[replay.isFraud == 1],
                            replay[replay.isFraud == 0].sample(n=replay_legit, random_state=seed)])
    wins = labelled_window if isinstance(labelled_window, list) else [labelled_window]
    parts, frauds = [replay[FEATURES + ["isFraud"]]], []
    for win in wins:                                # H7: one or more labelled windows, each as one window
        fraud = win[win.isFraud == 1]
        legit = win[win.isFraud == 0]
        legit = legit.sample(n=min(RETRAIN_LEGIT, len(legit)), random_state=seed)
        parts += [fraud[FEATURES + ["isFraud"]], legit[FEATURES + ["isFraud"]]]
        frauds.append(fraud[FEATURES + ["isFraud"]])
    parts += frauds * oversample
    data = pd.concat(parts, ignore_index=True)
    m = RandomForestClassifier(n_estimators=N_TREES, min_samples_leaf=LEAF, max_features="sqrt",
                               class_weight="balanced", n_jobs=_STATE["n_jobs"], random_state=seed)
    m.fit(data[FEATURES], data["isFraud"])
    return m


def _metrics(y, p, inj, cut=THRESHOLD):
    pred = p >= cut
    fraud = y == 1
    out = {
        "n": len(y), "n_fraud": int(fraud.sum()), "flagged": int(pred.sum()),
        "tp": int((pred & fraud).sum()),
    }
    out["recall"] = out["tp"] / out["n_fraud"] if out["n_fraud"] else np.nan
    out["precision"] = out["tp"] / out["flagged"] if out["flagged"] else np.nan
    out["auc_pr"] = average_precision_score(y, p) if 0 < out["n_fraud"] < len(y) else np.nan
    real = fraud & ~inj
    injf = fraud & inj
    out["recall_real"] = (pred & real).sum() / real.sum() if real.sum() else np.nan
    out["recall_injected"] = (pred & injf).sum() / injf.sum() if injf.sum() else np.nan
    return out


def run(detector, seed, magnitude=0, onset=None, label_delay=0, bootstrap=True,
        replay_legit=REPLAY_LEGIT, oversample=NEW_FRAUD_OVERSAMPLE, pattern=None, train_windows=1, recal=False):
    """train_windows: retrain on the last N labelled windows (H7); 0 = every labelled window so far.
    recal (H9): after the first retrain flag the top-q share of each window (alert budget) instead of using
    the frozen threshold; q = share the base model flags at the frozen threshold on the first window."""
    """One closed-loop run. magnitude=0 -> no injected drift. Returns (summary, per-window df)."""
    test, base, windows = _STATE["test"], _STATE["base"], _STATE["windows"]
    rng = np.random.default_rng(seed)
    reg = D.registry(seed)
    if pattern is None and magnitude > 0:
        pattern = DI.draw_pattern(np.random.default_rng(10_000 + seed))  # same pattern across detectors
    inj_rng = np.random.default_rng(20_000 + seed)                     # same injected rows across detectors
    boot_rng = np.random.default_rng(30_000 + seed)                    # same bootstrap across detectors

    det = reg[detector]()
    model, model_id = None, 0          # None -> base model (cached scores)
    pending = []                       # (window, model_id, err_all, err_fraud, scores) awaiting labels
    history = {}                       # window -> transactions (for retraining once labelled)
    rows, alarms, retrain_secs = [], [], []
    n_floor = 0
    q0 = float((test.p_base.values[_STATE["idx"][windows[0]]] >= THRESHOLD).mean())

    for w in windows:
        idx = _STATE["idx"][w]
        if bootstrap:
            idx = boot_rng.choice(idx, size=len(idx), replace=True)
        win = test.iloc[idx][FEATURES + ["txn_type", "isFraud", "p_base"]].copy()
        win["injected"] = 0
        if magnitude > 0 and w >= onset:
            inj = DI.generate(pattern, magnitude, inj_rng)
            inj["p_base"] = base.predict_proba(inj[FEATURES])[:, 1]
            win = pd.concat([win, inj], ignore_index=True)
        win = win.sample(frac=1.0, random_state=int(rng.integers(1 << 31))).reset_index(drop=True)

        p_static = win["p_base"].values
        p = p_static if model is None else model.predict_proba(win[FEATURES])[:, 1]
        y = win["isFraud"].values
        inj_mask = win["injected"].values == 1
        cut = float(np.quantile(p, 1 - q0)) if (recal and model is not None) else THRESHOLD
        m = _metrics(y, p, inj_mask, cut)
        ms = _metrics(y, p_static, inj_mask)
        pred = p >= cut
        err_all = (pred != (y == 1)).astype(np.int8)
        err_fraud = (~pred[y == 1]).astype(np.int8)
        pending.append((w, model_id, err_all, err_fraud, p))
        history[w] = win
        if train_windows:                          # keep only the labelled windows a retrain can use
            for old in [k for k in history if k < w - label_delay - (train_windows - 1)]:
                del history[old]

        # ---- trigger
        if isinstance(det, (D.Periodic, D.Never, D.ScoreKS)):
            fired = det.update_window(err_all, err_fraud, p)        # needs no labels
        else:
            fired = False
            for x in pending:                                       # labelled + scored by current model
                if x[0] <= w - label_delay and x[1] == model_id:
                    fired = det.update_window(x[2], x[3], x[4]) or fired
        pending = [x for x in pending if x[0] > w - label_delay]

        retrained = False
        floor = fired and getattr(det, "last_was_floor", False)   # HYBRID scheduled retrain, not an alarm
        if fired:
            if not floor:
                alarms.append(w)
            n_floor += floor
            labelled_df = history.get(w - label_delay)
            if labelled_df is not None:            # no labels yet -> can't retrain
                t0 = time.time()
                usable = [history[k] for k in sorted(history) if k <= w - label_delay]
                if train_windows:
                    usable = usable[-train_windows:]
                model = _retrain(usable if len(usable) > 1 else labelled_df, seed, replay_legit, oversample)
                retrain_secs.append(time.time() - t0)
                model_id += 1
                if floor and getattr(det, "keep_on_floor", False):
                    det.reset_floor()                   # H9: floor retrain keeps the trigger's reference
                else:
                    det = reg[detector]()
                retrained = True
        rows.append({"window_id": w, "model_id": model_id, "alarm": fired and not floor, "floor": floor,
                     "retrained": retrained,
                     **m, **{f"static_{k}": v for k, v in ms.items()}})

    df = pd.DataFrame(rows)
    s = _summarise(df, alarms, detector, seed, magnitude, onset, label_delay, retrain_secs, pattern)
    s["n_floor"] = n_floor
    return s, df


def _summarise(df, alarms, detector, seed, magnitude, onset, label_delay, retrain_secs, pattern):
    s = {"detector": detector, "seed": seed, "magnitude": magnitude, "onset": onset,
         "label_delay": label_delay, "n_alarms": len(alarms), "n_retrains": int(df.retrained.sum()),
         "retrain_sec_mean": float(np.mean(retrain_secs)) if retrain_secs else np.nan,
         "family": pattern["family"] if pattern else None}
    if magnitude == 0:
        s["false_alarms"] = len(alarms)
        s["delay"] = np.nan          # keep one fixed schema for every run (CSV is appended)
        s["missed"] = np.nan
        post = df
    else:
        s["false_alarms"] = sum(a < onset for a in alarms)
        hits = [a for a in alarms if a >= onset]
        s["delay"] = (hits[0] - onset) if hits else np.nan
        max_delay = 72 // _STATE.get("window_hours", 24)    # 72 h; = 3 windows for daily windows
        s["missed"] = (not hits) or (hits[0] - onset > max_delay)
        post = df[df.window_id >= onset]
    s["recall_post"] = post.recall.mean()
    s["precision_post"] = post.precision.mean()
    s["auc_pr_post"] = post.auc_pr.mean()
    s["recall_real_post"] = post.recall_real.mean()
    s["static_recall_real_post"] = post.static_recall_real.mean()
    s["recall_injected_post"] = post.recall_injected.mean() if magnitude else np.nan
    s["static_recall_post"] = post.static_recall.mean()
    return s
