"""Closed-loop prequential simulation on IEEE-CIS weekly windows (real drift, no injection).
Same loop semantics as stream_runner.py (label delay, detector reset on retrain)."""
import os
import sys
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score

sys.path.insert(0, os.path.dirname(__file__))
import detectors as D  # noqa: E402
import ieee_data as ID  # noqa: E402

OVERSAMPLE = 5
RETRAIN_LEGIT = 20_000
_S = {}


def init_worker(n_jobs=2, window_days=7):
    """window_days=7 -> weekly windows (H5-H7). H8 uses 3: the 'week' column then holds consecutive
    3-day window ids (training period unchanged: the first 8 weeks)."""
    df = ID.stream()
    if window_days != 7:
        d = ID.days()
        assert ((d // 7) == df.week.values).all()
        df = df.copy()
        df["week"] = np.where(d < 7 * ID.TRAIN_WEEKS, df.week.values,
                              ID.TRAIN_WEEKS + (d - 7 * ID.TRAIN_WEEKS) // window_days)
    model, thr, replay = ID.base_model_and_replay()
    model.set_params(n_jobs=n_jobs)
    feats = ID.features(df)
    stream = df[df.week >= ID.TRAIN_WEEKS].copy()
    stream["p_base"] = model.predict_proba(stream[feats])[:, 1]
    _S.update(stream=stream, feats=feats, thr=thr, replay=replay, n_jobs=n_jobs,
              weeks=sorted(stream.week.unique()),
              idx={w: np.flatnonzero(stream.week.values == w) for w in stream.week.unique()})


def _retrain(win, seed):
    feats = _S["feats"]
    wins = win if isinstance(win, list) else [win]          # H7: one or more labelled windows
    legits, frauds = [], []
    for w_ in wins:
        fraud, legit = w_[w_.isFraud == 1], w_[w_.isFraud == 0]
        legits.append(legit.sample(n=min(RETRAIN_LEGIT, len(legit)), random_state=seed)[feats + ["isFraud"]])
        frauds.append(fraud[feats + ["isFraud"]])
    data = pd.concat([_S["replay"][feats + ["isFraud"]]] + legits + frauds * (1 + OVERSAMPLE), ignore_index=True)
    m = RandomForestClassifier(n_estimators=ID.N_TREES, min_samples_leaf=ID.LEAF, max_features="sqrt",
                               class_weight="balanced", n_jobs=_S["n_jobs"], random_state=seed)
    return m.fit(data[feats], data.isFraud)


def run(detector, seed, label_delay=0, bootstrap=True, train_windows=1, recal=False):
    """train_windows: retrain on the last N labelled weeks (H7); 0 = every labelled week so far.
    recal (H9): after the first retrain flag the top-q share of each window (alert budget) instead of using
    the frozen threshold; q = share the base model flags at the frozen threshold on the first stream window."""
    st, feats, thr = _S["stream"], _S["feats"], _S["thr"]
    reg = D.registry(seed)
    det = reg[detector]()
    boot = np.random.default_rng(30_000 + seed)
    model, model_id, pending, history, rows, secs = None, 0, [], {}, [], []
    q0 = float((st.iloc[_S["idx"][_S["weeks"][0]]].p_base.values >= thr).mean())
    for w in _S["weeks"]:
        idx = _S["idx"][w]
        if bootstrap:
            idx = boot.choice(idx, size=len(idx), replace=True)
        win = st.iloc[idx]
        y = win.isFraud.values
        ps = win.p_base.values
        p = ps if model is None else model.predict_proba(win[feats])[:, 1]
        cut = float(np.quantile(p, 1 - q0)) if (recal and model is not None) else thr
        pred = p >= cut
        err_all = (pred != (y == 1)).astype(np.int8)
        err_fraud = (~pred[y == 1]).astype(np.int8)
        pending.append((w, model_id, err_all, err_fraud, p))
        history[w] = win
        if train_windows:
            for k in [k for k in history if k < w - label_delay - (train_windows - 1)]:
                del history[k]
        if isinstance(det, (D.Periodic, D.Never, D.ScoreKS)):
            fired = det.update_window(err_all, err_fraud, p)
        else:
            fired = False
            for x in pending:
                if x[0] <= w - label_delay and x[1] == model_id:
                    fired = det.update_window(x[2], x[3], x[4]) or fired
        pending = [x for x in pending if x[0] > w - label_delay]
        retrained = False
        floor = fired and getattr(det, "last_was_floor", False)   # HYBRID scheduled retrain, not an alarm
        if fired and (w - label_delay) in history:
            t0 = time.time()
            usable = [history[k] for k in sorted(history) if k <= w - label_delay]
            if train_windows:
                usable = usable[-train_windows:]
            model = _retrain(usable if len(usable) > 1 else history[w - label_delay], seed)
            secs.append(time.time() - t0)
            model_id += 1
            if floor and getattr(det, "keep_on_floor", False):
                det.reset_floor()                       # H9: floor retrain keeps the trigger's reference
            else:
                det = reg[detector]()
            retrained = True
        tp = int((pred & (y == 1)).sum())
        rows.append({"week": w, "n": len(y), "n_fraud": int(y.sum()), "alarm": fired and not floor,
                     "floor": floor, "retrained": retrained, "tp": tp, "flagged": int(pred.sum()),
                     "recall": tp / max(y.sum(), 1), "precision": tp / max(pred.sum(), 1),
                     "auc_pr": average_precision_score(y, p),
                     "static_auc_pr": average_precision_score(y, ps),
                     "static_recall": int(((ps >= thr) & (y == 1)).sum()) / max(y.sum(), 1)})
    df = pd.DataFrame(rows)
    s = {"detector": detector, "seed": seed, "label_delay": label_delay,
         "n_retrains": int(df.retrained.sum()), "n_alarms": int(df.alarm.sum()), "n_floor": int(df.floor.sum()),
         "auc_pr": df.auc_pr.mean(), "recall": df.recall.mean(), "precision": df.precision.mean(),
         "static_auc_pr": df.static_auc_pr.mean(), "static_recall": df.static_recall.mean(),
         "retrain_sec_mean": float(np.mean(secs)) if secs else np.nan}
    return s, df
