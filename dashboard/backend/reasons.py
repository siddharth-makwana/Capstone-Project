"""
Plain-language, per-transaction explanations from SHAP — shared by every place that needs
to say WHY a transaction was flagged: the manual prediction tester and SecureBank in main.py,
and the live transaction feed in simulator.py. One copy of the wording logic so a flagged
transaction is explained the same way everywhere.
"""
import numpy as np
import pandas as pd

TYPE_PHRASES = {
    "TRANSFER": "Transfers to another account",
    "CASH_OUT": "Cash withdrawals",
    "PAYMENT": "Bill / merchant payments",
    "CASH_IN": "Cash deposits",
    "DEBIT": "Auto-debits",
}


def shap_contributions(explainer, X):
    """Fraud-class SHAP contribution for every row/feature in X (a DataFrame of one or more
    rows). Returns an (n_rows, n_features) array — handles the shape SHAP returns varying by
    version (a [class0, class1] list, a stacked 3-D array, or already just the fraud class)."""
    shap_values = explainer.shap_values(X)
    if isinstance(shap_values, list):
        return np.asarray(shap_values[1])
    if np.ndim(shap_values) == 3:
        return shap_values[:, :, 1]
    return shap_values


def top_reasons_for_row(contrib_row, x_row, features, n=4):
    """contrib_row: this row's SHAP values (one per feature). x_row: the matching feature
    values (a Series, e.g. X.iloc[i]). Returns the n biggest contributions, each signed
    towards or away from fraud."""
    contrib_series = pd.Series(contrib_row, index=features).sort_values(key=abs, ascending=False)
    return [
        {
            "feature": feat,
            "value": float(x_row[feat]),
            "impact": float(val),
            "direction": "towards_fraud" if val > 0 else "away_from_fraud",
        }
        for feat, val in contrib_series.head(n).items()
    ]


def friendly_reason(feature: str, direction: str, value: float, txn_type: str) -> str:
    """Plain-language reason for one SHAP contribution. Wording depends on the actual value,
    because after a live retrain the same feature can push the other way (e.g. daytime or
    established recipients become risky once a daytime scam has been learned)."""
    towards = direction == "towards_fraud"
    if feature.startswith("type_"):
        kind = TYPE_PHRASES.get(txn_type, "This transaction type")
        return f"{kind} are currently a common route for fraud." if towards else f"{kind} are usually low-risk."
    if feature == "amount":
        if towards:
            return ("The amount is unusually large." if value >= 100000
                    else "This amount range matches a recently seen scam pattern.")
        return "The amount is within a normal range."
    if feature == "hour_of_day":
        if towards:
            night = value < 6 or value >= 22
            return ("It is happening late at night, when a large share of fraud occurs." if night
                    else "Recent scams have been happening at this time of day.")
        return "The time of day is normal for genuine transactions."
    if feature == "dest_is_new":
        if towards:
            return ("The recipient is a brand-new account with no history — typical of accounts opened to receive stolen money."
                    if value else "Recent scams have used established-looking recipient accounts.")
        return "The recipient account is well-established." if not value else "The recipient's account age isn't a concern here."
    if feature == "dest_fanin_count":
        if towards:
            return ("The recipient has received money from very few people so far." if value <= 2
                    else "The recipient is being paid by an unusually large number of people — a pattern seen in recent scams.")
        return "The recipient's number of senders looks normal."
    if feature == "amount_deviation_ratio":
        return ("This amount is far higher than your usual transaction size." if towards
                else "This amount matches your usual spending pattern.")
    if feature == "orig_txn_count":
        return "Your account activity pattern looks unusual." if towards else "Your account activity pattern looks normal."
    return f"{feature} contributed to this decision."


def explain_row(explainer, x_row_df, features, txn_type, n=3, decision_dir=None):
    """Convenience wrapper for a single-row DataFrame: returns up to n de-duplicated,
    human-readable reasons. If decision_dir ('towards_fraud' / 'away_from_fraud') is given,
    reasons are ordered so the ones agreeing with the actual decision come first — used by
    SecureBank so a blocked payment is explained by fraud signals, not by whatever happens
    to have the single largest |impact|."""
    contrib = shap_contributions(explainer, x_row_df)
    ranked = top_reasons_for_row(contrib[0], x_row_df.iloc[0], features, n=len(features))
    if decision_dir is not None:
        ranked = sorted(ranked, key=lambda r: r["direction"] != decision_dir)
    reasons = []
    for r in ranked:
        if decision_dir is not None and r["direction"] != decision_dir and reasons:
            break
        text = friendly_reason(r["feature"], r["direction"], r["value"], txn_type)
        if text not in reasons:
            reasons.append(text)
        if len(reasons) == n:
            break
    return reasons
