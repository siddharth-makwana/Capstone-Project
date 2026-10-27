-- DriftSentry Dashboard — Supabase Schema
-- Run this in Supabase Dashboard -> SQL Editor -> New Query -> Run

create table if not exists predictions (
  id bigserial primary key,
  created_at timestamptz default now(),
  amount numeric not null,
  transaction_type text not null,
  old_balance_dest numeric,
  new_balance_dest numeric,
  error_balance_dest numeric,
  orig_txn_count integer,
  amount_deviation_ratio numeric,
  dest_fanin_count integer,
  dest_is_new boolean,
  fraud_probability numeric not null,
  predicted_label boolean not null,
  threshold_used numeric not null
);

create table if not exists drift_alerts (
  id bigserial primary key,
  window_id integer not null,
  n_transactions integer,
  n_fraud integer,
  recall numeric not null,
  precision numeric,
  rolling_avg_recall numeric,
  recall_drop numeric,
  drift_detected boolean not null default false,
  logged_at timestamptz default now()
);

create table if not exists retrain_log (
  id bigserial primary key,
  trained_on_window integer not null,
  tested_on_window integer not null,
  recall_before numeric,
  recall_after numeric,
  precision_before numeric,
  precision_after numeric,
  retrain_time_sec numeric,
  retrained_at timestamptz default now()
);

-- Helpful indexes for the dashboard queries
create index if not exists idx_predictions_created_at on predictions (created_at desc);
create index if not exists idx_drift_alerts_window on drift_alerts (window_id);
create index if not exists idx_retrain_log_window on retrain_log (trained_on_window);
