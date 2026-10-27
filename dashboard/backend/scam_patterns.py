"""
Synthetic NEW fraud patterns ("concept drift") injected into real PaySim traffic by both the
offline experiment and the live simulator. PaySim itself shows no significant drift in its
held-out period, so drift has to be injected to test the detect -> retrain loop.

Each pattern is built to evade what the v5 base model learned (large amounts, brand-new
recipients, late-night timing), while still differing from genuine traffic in some feature,
so a retrained model CAN learn it:

  small_transfer_ring   TRANSFERs of 2k-25k to already-established recipients, in daytime.
                        Only ~2% of genuine TRANSFERs are this small.
  fake_merchant_billing PAYMENTs of 15k-150k to a "merchant" that many people pay, in daytime.
                        Genuine PaySim payments always go to a one-off merchant (fan-in 1).

Sender history features stay at the values genuine PaySim senders have (first transaction,
ratio 1.0), so the retrained model can't learn a shortcut on them.
"""
import numpy as np
import pandas as pd

from features import FEATURES, TRANSACTION_TYPES

PATTERNS = {
    "small_transfer_ring": "Small-value transfer ring (daytime transfers to established accounts)",
    "fake_merchant_billing": "Fake-merchant billing scam (daytime payments to a high-traffic 'merchant')",
}


def generate(pattern, n, rng):
    """Returns n fraud rows of the given pattern with FEATURES + txn_type + isFraud."""
    if pattern == "small_transfer_ring":
        txn_type = "TRANSFER"
        amount = np.clip(rng.lognormal(mean=np.log(9000), sigma=0.45, size=n), 2000, 25000)
        fanin = rng.integers(2, 7, size=n)
        hour = rng.integers(9, 19, size=n)
    elif pattern == "fake_merchant_billing":
        txn_type = "PAYMENT"
        amount = np.clip(rng.lognormal(mean=np.log(40000), sigma=0.45, size=n), 15000, 150000)
        fanin = rng.integers(15, 41, size=n)
        hour = rng.integers(9, 21, size=n)
    else:
        raise ValueError(f"unknown pattern {pattern}")

    df = pd.DataFrame({
        "amount": amount.round(2),
        "orig_txn_count": 1,
        "amount_deviation_ratio": 1.0,
        "dest_fanin_count": fanin,
        "dest_is_new": 0,
        "hour_of_day": hour,
    })
    for t in TRANSACTION_TYPES:
        df[f"type_{t}"] = int(t == txn_type)
    df["txn_type"] = txn_type
    df["isFraud"] = 1
    return df[FEATURES + ["txn_type", "isFraud"]]
