"""
One-time script: populates fake bank accounts + the demo user's profile,
so the "SecureBank" simulator has a realistic mix of accounts to send money to
(some clearly legitimate, some designed to look suspicious to the model).

Run once, after schema_bank_addon.sql has been executed in Supabase:
    python seed_bank_accounts.py
"""

import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise SystemExit("DATABASE_URL not set — check your .env file.")

print("Connecting to database (10s timeout)...")
conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
cur = conn.cursor()
print("Connected.")

# (account_number, display_name, account_type, balance, fanin_count, is_new_account)
ACCOUNTS = [
    ("ACC1001", "Rahul Sharma", "personal", 45000, 3, False),
    ("ACC1002", "Priya's Grocery Store", "merchant", 120000, 40, False),
    ("ACC1003", "Amit Verma", "personal", 8000, 1, False),
    ("ACC1004", "Sunita Patel", "personal", 67000, 2, False),
    ("ACC1005", "City Electric Board", "merchant", 900000, 500, False),
    # Brand-new accounts that have never received money — the pattern the model associates with
    # account-takeover fraud. A new account has, by definition, no previous senders (fanin 0).
    ("ACC1006", "QuickCash Traders Pvt Ltd", "merchant", 0, 0, True),
    ("ACC1007", "XYZ Holdings", "merchant", 0, 0, True),
]

cur.execute("delete from bank_accounts")
for acc in ACCOUNTS:
    cur.execute(
        """
        insert into bank_accounts (account_number, display_name, account_type, balance, fanin_count, is_new_account)
        values (%s,%s,%s,%s,%s,%s)
        """,
        acc,
    )
print(f"Seeded {len(ACCOUNTS)} bank accounts.")

cur.execute("delete from demo_user_stats")
cur.execute(
    """
    insert into demo_user_stats (user_id, display_name, balance, txn_count, running_avg_amount)
    values (%s,%s,%s,%s,%s)
    """,
    ("demo_user", "Siddharth", 500000, 0, 0),
)
print("Seeded demo user profile (Siddharth, balance 500000).")

cur.execute("delete from bank_transactions")
print("Cleared old bank_transactions history.")

conn.commit()
cur.close()
conn.close()
print("\nDone. SecureBank demo data is ready.")
