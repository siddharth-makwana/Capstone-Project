"""
Live transaction stream simulator — the closed loop, running in real time.

Streams REAL held-out PaySim transactions (never seen in training) and, from stage 2 on,
mixes in synthetic NEW scam patterns (scam_patterns.py). Every window is scored by the live
model, recall is monitored, drift is flagged with the same significance test as the offline
experiment (drift.py), and on drift the model is retrained on a replay buffer of the original
training data + the most recent labelled transactions, then hot-swapped into model_state so
/predict, /bank/send-money and this simulator all use it immediately.

Each retrain is validated prequentially: on the first window after the swap, the old and the
new model score the same unseen transactions, giving an honest recall-before vs recall-after.

Simplification: true labels are assumed to be known at the end of each window (in a real
bank, fraud labels arrive with a delay via chargebacks / customer reports).

A run ends by itself after the last stage (or when stopped). The base model is then restored:
the injected scams (e.g. small daytime transfers to known accounts) overlap with ordinary
SecureBank use, so leaving the adapted model live would make the other tabs block normal payments.
"""
import queue
import threading
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import psycopg2.extras

import drift
import model_state as ms
import reasons
import scam_patterns

TICK_SECONDS = 1.0
TXNS_PER_TICK = 10
WINDOW_SIZE = 200            # ~40 fraud cases per window at FRAUD_RATE -> recall is measurable
WINDOWS_PER_STAGE = 5
MAX_WINDOWS = WINDOWS_PER_STAGE * 3   # run ends after the last stage (~5 min at 10 txn/s)
FRAUD_RATE = 0.20            # far above real life, so a demo window holds enough fraud to measure
NEW_PATTERN_SHARE = 0.70     # in drift stages, this share of fraud comes from the new scam(s)
RECENT_BUFFER = 2 * WINDOW_SIZE

STAGES = ["baseline", "drift1", "drift2"]
STAGE_PATTERNS = {"baseline": [], "drift1": ["small_transfer_ring"],
                  "drift2": ["small_transfer_ring", "fake_merchant_billing"]}

_LEGIT = ms.STREAM_DF[ms.STREAM_DF["isFraud"] == 0].reset_index(drop=True)
_FRAUD = ms.STREAM_DF[ms.STREAM_DF["isFraud"] == 1].reset_index(drop=True)
_COLS = ms.FINAL_FEATURES + ["txn_type", "isFraud"]


def _fresh_state():
    return {
        "run_id": 0,
        "running": False,
        "finished": False,
        "stage_index": 0,
        "transactions_generated": 0,
        "window_seq": 0,
        "window": [],            # (true_label, pred_label, old_model_pred_label or None)
        "window_model": None,
        "window_explainer": None,
        "window_version": None,
        "history": [],           # (tp, n_fraud) of windows scored by the current model
        "recent": [],            # recent labelled feature rows for retraining
        "windows": [],           # closed windows of this run
        "retrain_events": [],
        "pending_eval": None,    # retrain event awaiting its before/after validation window
        "retraining": False,
        "recent_feed": [],
    }


STATE = _fresh_state()
_thread = None
_rng = np.random.default_rng()
_db = {"conn": None, "retry_after": 0.0}


def _current_stage():
    return STAGES[min(STATE["stage_index"], len(STAGES) - 1)]


# ---------------------------------------------------------------- generation
def _generate_batch(n):
    stage = _current_stage()
    is_fraud = _rng.random(n) < FRAUD_RATE
    n_fraud, n_legit = int(is_fraud.sum()), int((~is_fraud).sum())
    patterns = STAGE_PATTERNS[stage]

    parts = [_LEGIT.iloc[_rng.integers(0, len(_LEGIT), n_legit)][_COLS].assign(source="real")]
    if patterns:
        n_new = int((_rng.random(n_fraud) < NEW_PATTERN_SHARE).sum())
        chosen = _rng.choice(patterns, size=n_new)
        for p in patterns:
            k = int((chosen == p).sum())
            if k:
                parts.append(scam_patterns.generate(p, k, _rng).assign(source=p))
        n_fraud -= n_new
    parts.append(_FRAUD.iloc[_rng.integers(0, len(_FRAUD), n_fraud)][_COLS].assign(source="real"))
    batch = pd.concat(parts, ignore_index=True)
    return batch.sample(frac=1, random_state=int(_rng.integers(1 << 31))).reset_index(drop=True)


# ---------------------------------------------------------------- persistence (best effort)
# Rows are handed to a background writer thread, so a ~0.5 s round trip to Supabase never
# slows the stream itself. If the queue fills up (database down/slow), log rows are dropped.
_write_q = queue.Queue(maxsize=2000)


def _persist(sql, rows, template=None):
    if ms.DATABASE_URL:
        try:
            _write_q.put_nowait((sql, rows, template))
        except queue.Full:
            pass


def _writer():
    """After a failure, skips writes for 60s so an unreachable database doesn't pile up retries."""
    while True:
        sql, rows, template = _write_q.get()
        if time.time() < _db["retry_after"]:
            continue
        try:
            if _db["conn"] is None:
                _db["conn"] = ms.get_db()
            with _db["conn"].cursor() as cur:
                psycopg2.extras.execute_values(cur, sql, rows, template=template)
            _db["conn"].commit()
        except Exception as e:
            print(f"[simulator] WARNING: database write failed, pausing writes for 60s: {e}")
            try:
                if _db["conn"] is not None:
                    _db["conn"].close()
            except Exception:
                pass
            _db["conn"], _db["retry_after"] = None, time.time() + 60


threading.Thread(target=_writer, daemon=True).start()


# ---------------------------------------------------------------- retrain-buffer bookkeeping
def _buffer_mix(rows):
    """What the retrain buffer holds: legit rows, known (real PaySim) fraud, and fraud from each
    NEW scam pattern. Shown live on the dashboard so you can see new scams entering retraining."""
    mix = {"total": len(rows), "legit": 0, "known_fraud": 0,
           "new_patterns": {p: 0 for p in scam_patterns.PATTERNS}}
    for r in rows:
        if not r["isFraud"]:
            mix["legit"] += 1
        elif r.get("source", "real") == "real":
            mix["known_fraud"] += 1
        else:
            mix["new_patterns"][r["source"]] = mix["new_patterns"].get(r["source"], 0) + 1
    mix["new_pattern_fraud"] = sum(mix["new_patterns"].values())
    return mix


def _pattern_recall(win, pred_index):
    """Per-fraud-source catch rate in a window. pred_index 1 = live model, 2 = old (shadow) model."""
    out = {}
    for row in win:
        if not row[0]:
            continue
        src = row[3]
        d = out.setdefault(src, {"n": 0, "caught": 0})
        d["n"] += 1
        d["caught"] += int(bool(row[pred_index]))
    for d in out.values():
        d["recall"] = d["caught"] / d["n"] if d["n"] else None
    return out


# ---------------------------------------------------------------- retraining
def _retrain(run_id, recent_rows, reason, window_seq, old_model, drift_patterns=None, seq_range=None):
    STATE["retraining"] = True
    t0 = time.time()
    try:
        new_df = pd.DataFrame(recent_rows)
        new_model, n_rows = drift.retrain(ms.REPLAY_DF, new_df, ms.FINAL_FEATURES, ms.MIN_SAMPLES_LEAF)
        if STATE["run_id"] != run_id or not STATE["running"]:
            return   # simulation was restarted/stopped meanwhile — don't swap in a stale model
        version = f"v5_live_retrain_{datetime.now(timezone.utc).strftime('%H%M%S')}"
        ms.set_model(new_model, version)
        event = {
            "id": len(STATE["retrain_events"]) + 1,
            "trained_on_window": window_seq,
            "tested_on_window": None,
            "reason": reason,
            "version": version,
            "elapsed_sec": round(time.time() - t0, 1),
            "training_rows": int(n_rows),
            "recall_before": None, "recall_after": None,
            "precision_before": None, "precision_after": None,
            "status": "validating",
            # Proof that the new scam went into retraining: what the buffer held, how the new
            # fraud was oversampled, and which transactions (by feed #) were used.
            "training_mix": {**_buffer_mix(recent_rows), "replay_rows": int(len(ms.REPLAY_DF)),
                             "new_fraud_oversample": drift.NEW_FRAUD_OVERSAMPLE},
            "drift_window_patterns": drift_patterns or {},
            "rows_seq_from": seq_range[0] if seq_range else None,
            "rows_seq_to": seq_range[1] if seq_range else None,
            "pattern_recall": None,
            "_old_model": old_model,
        }
        STATE["retrain_events"].append(event)
        STATE["pending_eval"] = event
        print(f"[simulator] Retrained in {event['elapsed_sec']}s -> {version} ({n_rows:,} rows)")
    except Exception as e:
        print(f"[simulator] ERROR during retrain: {e}")
    finally:
        STATE["retraining"] = False


def _flagged_reasons(contrib_row, x_row, txn_type, n=3):
    """Up to n de-duplicated, human-readable reasons for ONE flagged transaction, ordered to
    prefer the features that actually pushed towards fraud (mirrors SecureBank's explanation
    in main.py, so a flagged transaction is explained the same way everywhere)."""
    ranked = reasons.top_reasons_for_row(contrib_row, x_row, ms.FINAL_FEATURES, n=len(ms.FINAL_FEATURES))
    ranked = sorted(ranked, key=lambda r: r["direction"] != "towards_fraud")
    out = []
    for r in ranked:
        if r["direction"] != "towards_fraud" and out:
            break
        text = reasons.friendly_reason(r["feature"], r["direction"], r["value"], txn_type)
        if text not in out:
            out.append(text)
        if len(out) == n:
            break
    return out


# ---------------------------------------------------------------- windows
def _start_window():
    model, explainer, version = ms.get_model(), ms.get_explainer(), ms.get_version()
    if version != STATE["window_version"]:
        STATE["history"] = []   # new model -> new monitoring baseline
    STATE["window_model"], STATE["window_explainer"], STATE["window_version"] = model, explainer, version
    STATE["window"] = []
    ev = STATE["pending_eval"]
    if ev is not None and ev["version"] != version:
        STATE["pending_eval"] = None   # superseded before it could be validated


def _rates(pairs):
    tp = sum(1 for t, p in pairs if t and p)
    n_fraud = sum(1 for t, _ in pairs if t)
    flagged = sum(1 for _, p in pairs if p)
    return tp, n_fraud, (tp / n_fraud if n_fraud else None), (tp / flagged if flagged else None)


def _close_window():
    win = STATE["window"]
    tp, n_fraud, recall, precision = _rates([(t, p) for t, p, _, _ in win])
    STATE["window_seq"] += 1
    seq, stage = STATE["window_seq"], _current_stage()

    ev = STATE["pending_eval"]
    if ev is not None and ev["version"] == STATE["window_version"]:
        _, _, r_old, p_old = _rates([(t, o) for t, _, o, _ in win])
        before, after = _pattern_recall(win, 2), _pattern_recall(win, 1)
        ev["pattern_recall"] = {
            src: {"n": after[src]["n"], "before": before[src]["recall"], "after": after[src]["recall"]}
            for src in after
        }
        ev.update({"tested_on_window": seq, "recall_before": r_old, "precision_before": p_old,
                   "recall_after": recall, "precision_after": precision, "status": "validated"})
        ev.pop("_old_model", None)
        STATE["pending_eval"] = None

    d = drift.check_drift(STATE["history"], tp, n_fraud)
    STATE["history"].append((tp, n_fraud))
    STATE["windows"].append({
        "window_seq": seq, "stage": stage, "n_transactions": len(win), "n_fraud": n_fraud,
        "recall": recall, "precision": precision,
        "rolling_avg_recall": d["reference_recall"], "recall_drop": d["recall_drop"],
        "z_score": d["z"], "drift_detected": d["drift_detected"], "model_version": STATE["window_version"],
    })
    _persist("insert into live_drift_windows (window_seq, stage, n_transactions, n_fraud, recall, "
             "rolling_avg_recall, drift_detected) values %s",
             [(seq, stage, len(win), n_fraud, recall, d["reference_recall"], d["drift_detected"])])

    # Don't retrain again if a retrained model was already swapped in while this window
    # was still being scored by the old one — it takes over from the next window.
    already_adapted = STATE["window_version"] != ms.get_version()
    if d["drift_detected"] and not STATE["retraining"] and not already_adapted:
        reason = f"recall dropped to {recall:.2f} (reference {d['reference_recall']:.2f}, z={d['z']:.1f})"
        recent = list(STATE["recent"])
        gen = STATE["transactions_generated"]
        threading.Thread(
            target=_retrain,
            args=(STATE["run_id"], recent, reason, seq, STATE["window_model"],
                  _pattern_recall(win, 1), (gen - len(recent) + 1, gen)),
            daemon=True,
        ).start()

    STATE["stage_index"] = min(seq // WINDOWS_PER_STAGE, len(STAGES) - 1)
    _start_window()


# ---------------------------------------------------------------- main loop
def _loop(run_id):
    _start_window()
    while STATE["running"] and STATE["run_id"] == run_id:
        n = min(TXNS_PER_TICK, WINDOW_SIZE - len(STATE["window"]))
        batch = _generate_batch(n)
        X = batch[ms.FINAL_FEATURES]
        probs = STATE["window_model"].predict_proba(X)[:, 1]
        preds = probs >= ms.OPERATING_THRESHOLD
        ev = STATE["pending_eval"]
        shadow = None
        if ev is not None and ev["version"] == STATE["window_version"]:
            shadow = ev["_old_model"].predict_proba(X)[:, 1] >= ms.OPERATING_THRESHOLD

        # Only flagged transactions get an explanation shown in the feed, so SHAP is computed
        # once for the whole tick's batch rather than once per transaction.
        contrib = reasons.shap_contributions(STATE["window_explainer"], X) if preds.any() else None

        stage = _current_stage()
        feed_rows = []
        for i, row in enumerate(batch.itertuples(index=False)):
            label = int(row.isFraud)
            flagged = bool(preds[i])
            STATE["window"].append((label, flagged, bool(shadow[i]) if shadow is not None else None, row.source))
            STATE["transactions_generated"] += 1
            feed_rows.append({
                "seq": STATE["transactions_generated"], "stage": stage, "transaction_type": row.txn_type,
                "amount": round(float(row.amount), 2), "true_label": bool(label),
                "predicted_label": flagged, "fraud_probability": round(float(probs[i]), 4),
                "pattern": row.source,
                "reasons": _flagged_reasons(contrib[i], X.iloc[i], row.txn_type) if flagged else [],
            })
        STATE["recent"].extend(batch[ms.FINAL_FEATURES + ["isFraud", "source"]].to_dict("records"))
        STATE["recent"] = STATE["recent"][-RECENT_BUFFER:]
        STATE["recent_feed"] = (STATE["recent_feed"] + feed_rows)[-50:]

        _persist("insert into simulated_transactions (stage, transaction_type, amount, true_label, "
                 "predicted_label, fraud_probability, window_seq) values %s",
                 [(r["stage"], r["transaction_type"], r["amount"], r["true_label"], r["predicted_label"],
                   r["fraud_probability"], STATE["window_seq"] + 1) for r in feed_rows])

        if len(STATE["window"]) >= WINDOW_SIZE:
            _close_window()
            if STATE["window_seq"] >= MAX_WINDOWS:
                STATE["finished"] = True
                stop()
                break
        time.sleep(TICK_SECONDS)


def start():
    global _thread
    if STATE["running"]:
        return False
    run_id = STATE["run_id"] + 1
    STATE.clear()
    STATE.update(_fresh_state())
    STATE.update({"run_id": run_id, "running": True})
    ms.reset_to_base_model()   # every run starts from the original model, so the drift is new to it
    _thread = threading.Thread(target=_loop, args=(run_id,), daemon=True)
    _thread.start()
    return True


def stop():
    was_running = STATE["running"]
    STATE["running"] = False
    if was_running:
        ms.reset_to_base_model()
        print("[simulator] Run ended — base model restored for the other tabs")
    return True


def _public_event(ev):
    return {k: v for k, v in ev.items() if not k.startswith("_")}


def status():
    last = STATE["retrain_events"][-1] if STATE["retrain_events"] else None
    return {
        "running": STATE["running"],
        "finished": STATE["finished"],
        "max_windows": MAX_WINDOWS,
        "stage": _current_stage(),
        "active_patterns": [scam_patterns.PATTERNS[p] for p in STAGE_PATTERNS[_current_stage()]],
        "transactions_generated": STATE["transactions_generated"],
        "window_seq": STATE["window_seq"],
        "window_size": WINDOW_SIZE,
        "windows_per_stage": WINDOWS_PER_STAGE,
        "recent_recall_history": [w["recall"] for w in STATE["windows"][-10:]],
        "retraining": STATE["retraining"],
        "last_retrain_info": {
            "reason": last["reason"], "version": last["version"], "elapsed_sec": last["elapsed_sec"],
            "recall_before": last["recall_before"], "recall_after": last["recall_after"],
            "training_rows": last["training_rows"], "status": last["status"],
        } if last else None,
        "model_version": ms.get_version(),
        "replay_buffer_ready": True,
        "retrain_buffer": _buffer_mix(STATE["recent"]),
        "retrain_buffer_capacity": RECENT_BUFFER,
        "drift_alerts": sum(1 for w in STATE["windows"] if w["drift_detected"]),
    }


def feed():
    return list(reversed(STATE["recent_feed"]))


def drift_windows(limit=50):
    return STATE["windows"][-limit:]


def retrain_events(limit=20):
    return [_public_event(ev) for ev in STATE["retrain_events"][-limit:]]
