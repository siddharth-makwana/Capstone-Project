"""
Drift detection + adaptation shared by the offline experiment (offline_drift_experiment.py)
and the live simulator (simulator.py), so both halves of the project use identical logic.

Detection: each window's recall is compared with the pooled recall of the last few windows
scored by the SAME model. Drift is flagged only when the drop is both large (>= MIN_DROP)
and statistically significant (one-sided two-proportion z-test, z >= DRIFT_Z, ~1% false-alarm
rate per window). A fixed "drop > x" rule alone fires on noise when a window holds only a few
hundred (or a few dozen) fraud cases.

Adaptation: retrain on a replay buffer of the original training data (so old fraud patterns
are not forgotten) plus the freshly labelled window(s), with the new window's fraud oversampled
so a large replay buffer doesn't drown out the new pattern.
"""
import math

import pandas as pd
from sklearn.ensemble import RandomForestClassifier

DRIFT_Z = 2.33
MIN_DROP = 0.10
REFERENCE_WINDOWS = 3
MIN_REFERENCE_WINDOWS = 2
NEW_FRAUD_OVERSAMPLE = 5


def check_drift(history, tp, n_fraud):
    """history: [(tp, n_fraud), ...] for previous windows scored by the current model.
    Returns reference recall, drop, z-score and the drift flag for the current window."""
    ref = [h for h in history[-REFERENCE_WINDOWS:] if h[1] > 0]
    result = {"reference_recall": None, "recall_drop": None, "z": None, "drift_detected": False}
    if n_fraud == 0 or len(ref) < MIN_REFERENCE_WINDOWS:
        return result
    ref_tp, ref_n = sum(h[0] for h in ref), sum(h[1] for h in ref)
    r_ref, r = ref_tp / ref_n, tp / n_fraud
    pooled = (ref_tp + tp) / (ref_n + n_fraud)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n_fraud + 1 / ref_n))
    z = (r_ref - r) / se if se > 0 else 0.0
    result.update({
        "reference_recall": r_ref,
        "recall_drop": r_ref - r,
        "z": z,
        "drift_detected": (r_ref - r) >= MIN_DROP and z >= DRIFT_Z,
    })
    return result


def retrain(replay_df, new_df, features, min_samples_leaf, n_estimators=200, seed=42):
    """replay_df / new_df: frames holding `features` + isFraud. Returns (model, n_training_rows)."""
    new_fraud = new_df[new_df["isFraud"] == 1]
    combined = pd.concat([replay_df, new_df] + [new_fraud] * NEW_FRAUD_OVERSAMPLE, ignore_index=True)
    model = RandomForestClassifier(
        n_estimators=n_estimators, min_samples_leaf=min_samples_leaf, max_features="sqrt",
        class_weight="balanced", n_jobs=-1, random_state=seed,
    )
    model.fit(combined[features], combined["isFraud"])
    return model, len(combined)
