-- DriftSentry Bank Simulator — additional tables
-- Run this in Supabase SQL Editor (in addition to the original schema.sql)

create table if not exists bank_accounts (
  account_number text primary key,
  display_name text not null,
  account_type text not null default 'personal',   -- 'personal' or 'merchant'
  balance numeric not null default 0,
  fanin_count integer not null default 0,
  is_new_account boolean not null default false,
  created_at timestamptz default now()
);

create table if not exists demo_user_stats (
  user_id text primary key,
  display_name text not null default 'Siddharth',
  balance numeric not null default 500000,
  txn_count integer not null default 0,
  running_avg_amount numeric not null default 0
);

create table if not exists bank_transactions (
  id bigserial primary key,
  created_at timestamptz default now(),
  recipient_account text not null,
  recipient_name text,
  amount numeric not null,
  transfer_type text not null,
  fraud_probability numeric not null,
  status text not null,             -- 'success' or 'blocked'
  reasons jsonb
);

create index if not exists idx_bank_transactions_created on bank_transactions (created_at desc);
