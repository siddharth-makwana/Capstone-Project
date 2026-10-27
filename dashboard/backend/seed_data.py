"""
One-time script: uploads your already-computed Phase 6/7/8 results
(streaming_simulation_results.csv is not needed directly — drift_detection_results.csv
already contains recall + precision + rolling average + alert flag per window)
into the Supabase drift_alerts and retrain_log tables, so the dashboard
has real history to show immediately.

Run once, after creating the tables (schema.sql) and setting up .env:
    python seed_data.py
"""

import os
import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
MODEL_BASE_PATH = os.getenv("MODEL_BASE_PATH", "./")

if not DATABASE_URL:
    raise SystemExit("DATABASE_URL not set — copy .env.example to .env and fill it in first.")

print("Connecting to database (10s timeout)...")
try:
    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
except psycopg2.OperationalError as e:
    raise SystemExit(
        f"\nCould not connect within 10 seconds: {e}\n"
        "This usually means the port is blocked by your network/firewall, or the "
        "DATABASE_URL host/port is wrong. Things to try:\n"
        "  1. Double-check the connection string in .env (copy it fresh from Supabase\n"
        "     Project Settings -> Database -> Connection string -> Transaction pooler).\n"
        "  2. Try port 6543 instead of 5432 in that same string (transaction pooler port).\n"
        "  3. Try a different network (some ISPs/college wifi block outbound DB ports)."
    )
print("Connected.")
cur = conn.cursor()

# ============================================================
# SEED: drift_alerts (from Phase 7 output)
# ============================================================
drift_path = os.path.join(MODEL_BASE_PATH, "drift_detection_results.csv")
drift_df = pd.read_csv(drift_path)

cur.execute("delete from drift_alerts")  # clean re-seed, safe to re-run
for _, row in drift_df.iterrows():
    cur.execute(
        """
        insert into drift_alerts
        (window_id, n_transactions, n_fraud, recall, precision, rolling_avg_recall, recall_drop, drift_detected)
        values (%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            int(row["window_id"]),
            int(row.get("n_transactions", 0)) if not pd.isna(row.get("n_transactions", None)) else None,
            int(row.get("n_fraud", 0)) if not pd.isna(row.get("n_fraud", None)) else None,
            float(row["recall"]),
            float(row.get("precision")) if not pd.isna(row.get("precision", None)) else None,
            float(row["rolling_avg_recall"]) if not pd.isna(row["rolling_avg_recall"]) else None,
            float(row["recall_drop"]) if not pd.isna(row["recall_drop"]) else None,
            bool(row["drift_detected"]),
        ),
    )
print(f"Seeded {len(drift_df)} rows into drift_alerts")

# ============================================================
# SEED: retrain_log (from Phase 8 output)
# ============================================================
retrain_path = os.path.join(MODEL_BASE_PATH, "retrain_log.csv")
retrain_df = pd.read_csv(retrain_path)

cur.execute("delete from retrain_log")
for _, row in retrain_df.iterrows():
    cur.execute(
        """
        insert into retrain_log
        (trained_on_window, tested_on_window, recall_before, recall_after,
         precision_before, precision_after, retrain_time_sec)
        values (%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            int(row["trained_on_window"]),
            int(row["tested_on_window"]),
            float(row["recall_before_retrain"]),
            float(row["recall_after_retrain"]),
            float(row["precision_before_retrain"]),
            float(row["precision_after_retrain"]),
            float(row.get("retrain_time_sec", 0)) if not pd.isna(row.get("retrain_time_sec", None)) else None,
        ),
    )
print(f"Seeded {len(retrain_df)} rows into retrain_log")

conn.commit()
cur.close()
conn.close()
print("\nDone. Your Supabase database now has real historical data.")
