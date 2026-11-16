"""Seeded, jittered versions of the two new-fraud families in dashboard/backend/scam_patterns.py.

Each seed draws its own pattern parameters, so results are not tuned to one hand-picked
attack. Rows are generated in feature space (same limitation as v1; noted in the paper).
"""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "dashboard", "backend"))
from features import FEATURES, TRANSACTION_TYPES  # noqa: E402

FAMILIES = ("small_transfer_ring", "fake_merchant_billing")


def draw_pattern(rng):
    fam = FAMILIES[int(rng.integers(len(FAMILIES)))]
    if fam == "small_transfer_ring":
        p = dict(family=fam, txn_type="TRANSFER", amt_median=float(rng.uniform(5000, 14000)),
                 amt_lo=2000, amt_hi=25000, fan_lo=int(rng.integers(2, 4)), fan_hi=int(rng.integers(5, 9)),
                 hour_lo=int(rng.integers(7, 11)), hour_hi=int(rng.integers(17, 21)))
    else:
        p = dict(family=fam, txn_type="PAYMENT", amt_median=float(rng.uniform(25000, 60000)),
                 amt_lo=15000, amt_hi=150000, fan_lo=int(rng.integers(10, 20)), fan_hi=int(rng.integers(30, 50)),
                 hour_lo=int(rng.integers(7, 11)), hour_hi=int(rng.integers(19, 23)))
    p["sigma"] = float(rng.uniform(0.3, 0.6))
    return p


def generate(p, n, rng):
    amount = np.clip(rng.lognormal(np.log(p["amt_median"]), p["sigma"], size=n), p["amt_lo"], p["amt_hi"])
    df = pd.DataFrame({
        "amount": amount.round(2),
        "orig_txn_count": 1,
        "amount_deviation_ratio": 1.0,
        "dest_fanin_count": rng.integers(p["fan_lo"], p["fan_hi"] + 1, size=n),
        "dest_is_new": 0,
        "hour_of_day": rng.integers(p["hour_lo"], p["hour_hi"] + 1, size=n),
    })
    for t in TRANSACTION_TYPES:
        df[f"type_{t}"] = int(t == p["txn_type"])
    df["txn_type"] = p["txn_type"]
    df["isFraud"] = 1
    df["injected"] = 1
    return df[FEATURES + ["txn_type", "isFraud", "injected"]]
