-- DriftSentry Live Simulator — additional tables
-- Run this in Supabase SQL Editor (in addition to schema.sql and schema_bank_addon.sql)

create table if not exists simulated_transactions (
  id bigserial primary key,
  created_at timestamptz default now(),
  stage text not null,
  transaction_type text not null,
  amount numeric not null,
  true_label boolean not null,
  predicted_label boolean not null,
  fraud_probability numeric not null,
  window_seq integer not null
);

create table if not exists live_drift_windows (
  id bigserial primary key,
  window_seq integer not null,
  stage text not null,
  n_transactions integer not null,
  n_fraud integer not null,
  recall numeric,
  rolling_avg_recall numeric,
  drift_detected boolean not null default false,
  logged_at timestamptz default now()
);

create index if not exists idx_sim_txn_window on simulated_transactions (window_seq);
create index if not exists idx_live_drift_seq on live_drift_windows (window_seq);
