"""
DriftSentry FastAPI Backend
Serves the trained v5 model for live predictions, and reads/writes
history to Supabase (Postgres) so the React dashboard has real data.

Run locally:
    cd dashboard/backend
    python -m venv venv && source venv/bin/activate   (first time only)
    pip install -r requirements.txt
    cp .env.example .env      # then fill in your real DATABASE_URL
    uvicorn main:app --reload --port 8000
"""

import threading
from contextlib import contextmanager
from datetime import datetime
from typing import Optional

import pandas as pd
import psycopg2.extras
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import model_state as ms
import reasons
import simulator

# Held-out test results of the base model, written by train_model.py (used for the /metrics card)
KNOWN_METRICS = {**ms.TEST_METRICS, "model_version": ms.BASE_VERSION}


@contextmanager
def get_db():
    if not ms.DATABASE_URL:
        raise HTTPException(status_code=500, detail="DATABASE_URL not configured in .env")
    pool = ms.get_pool()
    conn = pool.getconn()
    broken = False
    try:
        yield conn
    except psycopg2.Error:
        broken = True   # don't hand a possibly-dead connection to the next request
        raise
    finally:
        if not broken and not conn.closed:
            conn.rollback()   # end any open read transaction before returning it to the pool
        pool.putconn(conn, close=broken or bool(conn.closed))


app = FastAPI(title="DriftSentry API")

# Open a few database connections in the background, so the first page load doesn't pay for them
if ms.DATABASE_URL:
    threading.Thread(target=ms.warm_pool, daemon=True).start()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _shap_top_reasons(X, n=4):
    contrib = reasons.shap_contributions(ms.get_explainer(), X)
    return reasons.top_reasons_for_row(contrib[0], X.iloc[0], ms.FINAL_FEATURES, n=n)


# ============================================================
# REQUEST / RESPONSE SCHEMAS
# ============================================================
class TransactionInput(BaseModel):
    amount: float = Field(..., gt=0, description="Transaction amount")
    transaction_type: str = Field(..., description="One of CASH_IN, CASH_OUT, DEBIT, PAYMENT, TRANSFER")
    old_balance_dest: float = Field(0, ge=0)
    new_balance_dest: float = Field(0, ge=0)
    orig_txn_count: int = Field(1, ge=1, description="How many transactions this sender has made so far")
    amount_deviation_ratio: float = Field(1.0, description="This amount / sender's historical average amount")
    dest_fanin_count: int = Field(1, ge=1, description="How many distinct senders this destination has received from")
    dest_is_new: bool = Field(False, description="Is this the destination account's first-ever transaction?")
    hour_of_day: Optional[int] = Field(None, ge=0, le=23, description="Hour the transaction happens (defaults to now)")


class PredictionResponse(BaseModel):
    fraud_probability: float
    predicted_label: bool
    threshold_used: float
    top_reasons: list


# ============================================================
# CORE ENDPOINTS
# ============================================================
@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": ms.get_model() is not None, "n_features": len(ms.FINAL_FEATURES)}


@app.post("/predict", response_model=PredictionResponse)
def predict(txn: TransactionInput):
    if txn.transaction_type not in ms.TRANSACTION_TYPES:
        raise HTTPException(status_code=400, detail=f"transaction_type must be one of {ms.TRANSACTION_TYPES}")

    row = ms.build_feature_row(
        txn.amount, txn.transaction_type, txn.old_balance_dest, txn.new_balance_dest,
        txn.orig_txn_count, txn.amount_deviation_ratio, txn.dest_fanin_count, txn.dest_is_new,
        hour_of_day=txn.hour_of_day,
    )
    X = pd.DataFrame([row])[ms.FINAL_FEATURES]

    model = ms.get_model()
    prob = float(model.predict_proba(X)[0][1])
    label = prob >= ms.OPERATING_THRESHOLD
    top_reasons = _shap_top_reasons(X)

    try:
        with get_db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                insert into predictions
                (amount, transaction_type, old_balance_dest, new_balance_dest, error_balance_dest,
                 orig_txn_count, amount_deviation_ratio, dest_fanin_count, dest_is_new,
                 fraud_probability, predicted_label, threshold_used)
                values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    txn.amount, txn.transaction_type, txn.old_balance_dest, txn.new_balance_dest,
                    row["errorBalanceDest"], txn.orig_txn_count, txn.amount_deviation_ratio,
                    txn.dest_fanin_count, txn.dest_is_new, prob, label, ms.OPERATING_THRESHOLD,
                ),
            )
            conn.commit()
    except Exception as e:
        print(f"[WARN] Could not save prediction to Supabase: {e}")

    return PredictionResponse(
        fraud_probability=round(prob, 4),
        predicted_label=label,
        threshold_used=ms.OPERATING_THRESHOLD,
        top_reasons=top_reasons,
    )


@app.get("/metrics")
def get_metrics():
    with get_db() as conn, conn.cursor() as cur:
        cur.execute("select count(*), count(*) filter (where predicted_label) from predictions")
        n_predictions, n_flagged = cur.fetchone()

    return {
        **KNOWN_METRICS,
        "live_predictions_made": n_predictions,
        "live_flagged_as_fraud": n_flagged,
        "current_model_version": ms.get_version(),
    }


@app.get("/drift-history")
def get_drift_history():
    with get_db() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("select * from drift_alerts order by window_id asc")
        rows = cur.fetchall()
    return {"count": len(rows), "windows": rows}


@app.get("/retrain-log")
def get_retrain_log():
    with get_db() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("select * from retrain_log order by id asc")
        rows = cur.fetchall()
    return {"count": len(rows), "events": rows}


# ============================================================
# BANK SIMULATOR — "SecureBank" (fictional bank, demo only)
# Wraps the same model with everyday banking language, so a non-technical
# viewer (like a reviewer/teacher) sees a realistic send-money experience
# instead of raw ML feature fields.
# ============================================================

TRANSFER_TYPE_MAP = {
    "Send to Bank Account": "TRANSFER",
    "Withdraw Cash (ATM)": "CASH_OUT",
    "Pay Bill / Merchant": "PAYMENT",
    "Deposit Cash": "CASH_IN",
    "Auto-Debit / EMI": "DEBIT",
}

class SendMoneyRequest(BaseModel):
    recipient_account: str
    amount: float = Field(..., gt=0)
    transfer_type_label: str = Field(..., description=f"One of {list(TRANSFER_TYPE_MAP.keys())}")


@app.get("/bank/profile")
def bank_profile():
    with get_db() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("select * from demo_user_stats where user_id = 'demo_user'")
        profile = cur.fetchone()
    if not profile:
        raise HTTPException(status_code=404, detail="Demo user not seeded — run seed_bank_accounts.py first.")
    return profile


@app.get("/bank/accounts")
def bank_accounts():
    with get_db() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("select account_number, display_name, account_type from bank_accounts order by display_name asc")
        rows = cur.fetchall()
    return {"accounts": rows, "transfer_types": list(TRANSFER_TYPE_MAP.keys())}


@app.get("/bank/transactions")
def bank_transactions(limit: int = 20):
    with get_db() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("select * from bank_transactions order by created_at desc limit %s", (limit,))
        rows = cur.fetchall()
    return {"transactions": rows}


@app.post("/bank/send-money")
def send_money(req: SendMoneyRequest):
    if req.transfer_type_label not in TRANSFER_TYPE_MAP:
        raise HTTPException(status_code=400, detail=f"transfer_type_label must be one of {list(TRANSFER_TYPE_MAP.keys())}")
    internal_type = TRANSFER_TYPE_MAP[req.transfer_type_label]

    with get_db() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("select * from bank_accounts where account_number = %s", (req.recipient_account,))
        recipient = cur.fetchone()
        if not recipient:
            recipient = {
                "account_number": req.recipient_account,
                "display_name": req.recipient_account,
                "balance": 0,
                "fanin_count": 0,
                "is_new_account": True,
            }
        # dest_fanin_count counts DISTINCT senders (same as in training): only grows the
        # first time the demo user pays this recipient
        cur.execute(
            "select 1 from bank_transactions where recipient_account = %s and status = 'success' limit 1",
            (req.recipient_account,),
        )
        paid_before = cur.fetchone() is not None

        cur.execute("select * from demo_user_stats where user_id = 'demo_user'")
        user = cur.fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="Demo user not seeded — run seed_bank_accounts.py first.")

        if user["balance"] < req.amount:
            raise HTTPException(status_code=400, detail="Insufficient balance.")

    old_balance_dest = float(recipient["balance"])
    new_balance_dest = old_balance_dest + req.amount
    orig_txn_count = int(user["txn_count"]) + 1
    prior_avg = float(user["running_avg_amount"])
    amount_deviation_ratio = req.amount / (prior_avg + 1) if prior_avg > 0 else 1.0
    fanin_increment = 0 if paid_before else 1
    dest_fanin_count = int(recipient["fanin_count"]) + fanin_increment
    dest_is_new = bool(recipient["is_new_account"])

    row = ms.build_feature_row(
        req.amount, internal_type, old_balance_dest, new_balance_dest,
        orig_txn_count, amount_deviation_ratio, dest_fanin_count, dest_is_new,
        hour_of_day=datetime.now().hour,
    )
    X = pd.DataFrame([row])[ms.FINAL_FEATURES]

    model = ms.get_model()
    prob = float(model.predict_proba(X)[0][1])
    blocked = prob >= ms.OPERATING_THRESHOLD
    # Explain the decision with the factors that pushed TOWARDS it (fraud if blocked, legit if approved)
    decision_dir = "towards_fraud" if blocked else "away_from_fraud"
    explanation = reasons.explain_row(ms.get_explainer(), X, ms.FINAL_FEATURES, internal_type,
                                      n=3, decision_dir=decision_dir)

    with get_db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            insert into bank_transactions
            (recipient_account, recipient_name, amount, transfer_type, fraud_probability, status, reasons)
            values (%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                req.recipient_account, recipient["display_name"], req.amount, req.transfer_type_label,
                prob, "blocked" if blocked else "success", psycopg2.extras.Json(explanation),
            ),
        )

        new_avg = ((prior_avg * user["txn_count"]) + req.amount) / orig_txn_count
        cur.execute(
            "update demo_user_stats set txn_count = %s, running_avg_amount = %s"
            + ("" if blocked else ", balance = balance - %s")
            + " where user_id = 'demo_user'",
            (orig_txn_count, new_avg) if blocked else (orig_txn_count, new_avg, req.amount),
        )

        if not blocked:
            cur.execute(
                """
                insert into bank_accounts (account_number, display_name, balance, fanin_count, is_new_account)
                values (%s,%s,%s,%s,%s)
                on conflict (account_number) do update
                set balance = bank_accounts.balance + %s,
                    fanin_count = bank_accounts.fanin_count + %s,
                    is_new_account = false
                """,
                (req.recipient_account, recipient["display_name"], req.amount, 1, False,
                 req.amount, fanin_increment),
            )
        conn.commit()

    return {
        "status": "blocked" if blocked else "success",
        "fraud_probability": round(prob, 4),
        "recipient_name": recipient["display_name"],
        "amount": req.amount,
        "message": (
            f"Transaction blocked — suspicious activity detected (risk score {prob*100:.0f}%)."
            if blocked
            else f"₹{req.amount:,.0f} sent to {recipient['display_name']} successfully."
        ),
        "reasons": explanation,
    }


# ============================================================
# LIVE STREAM SIMULATOR — evolving fraud patterns, live drift
# detection, and automatic retraining
# ============================================================
@app.post("/simulator/start")
def simulator_start():
    started = simulator.start()
    return {"started": started, "status": simulator.status()}


@app.post("/simulator/stop")
def simulator_stop():
    simulator.stop()
    return {"stopped": True, "status": simulator.status()}


@app.get("/simulator/status")
def simulator_status():
    return simulator.status()


@app.get("/simulator/feed")
def simulator_feed():
    return {"transactions": simulator.feed()}


# The live endpoints below serve the CURRENT run from memory. Windows are also logged to
# live_drift_windows as history, but reading them back would mix earlier runs into the chart.
# Live retrain events are kept out of the retrain_log table, which holds the offline
# (Phase 8) validation results shown on the Analyst tab.
@app.get("/simulator/drift-windows")
def simulator_drift_windows(limit: int = 50):
    return {"windows": simulator.drift_windows(limit)}


@app.get("/simulator/retrain-events")
def simulator_retrain_events(limit: int = 20):
    return {"events": simulator.retrain_events(limit)}
