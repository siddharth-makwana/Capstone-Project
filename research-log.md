# Research log

## 2026-11-16 — Bootstrap
- Reviewed paper v1 against code/data and 17+ related works → `paper/DriftSentry_Review_and_Publication_Plan.md`.
- Installed Orchestra AI Research Skills (95 skills); running autoresearch workflow.
- Reframed question: not "does a retrain loop work" (trivially yes on injected drift) but
  "is a gated class-conditional window test a better trigger than standard detectors, and
  what does label delay do to it?"
- Built shared harness: `src/paysim_data.py`, `src/detectors.py` (16 triggers incl. river
  DDM/EDDM/ADWIN/PH/HDDM, STEPD, fraud-class variants, label-free KS, periodic schedules),
  `src/drift_injection.py` (seeded jittered patterns), `src/stream_runner.py` (prequential loop
  with label delay and bootstrap).
- Sanity check: harness reproduces v1 numbers (w20 recall 0.487 vs paper 0.481; 0.89 after retrain).
- Protocols for H1, H2 written before running (see experiments/*/protocol.md).

## 2026-11-16 — H2 part A (audit) — CONFIRMATORY
- Univariate AUC (held-out): amount 0.80, type_TRANSFER 0.71, hour_of_day 0.68, dest_fanin 0.61,
  dest_is_new 0.60, orig_txn_count 0.50, amount_deviation_ratio 0.50.
- Prediction "hour AUC > 0.7" NOT met (0.68) — but the rate gap (28.7% vs 1.8% of txns at 0–6h)
  confirms the uniform-injection artifact.
- EXPLORATORY: the two sender-history features are dead (AUC 0.50): PaySim senders almost never repeat.
- Smoke test EXPLORATORY: label-free KS on scores fires at every opportunity (= Periodic-3) because
  PaySim's legit volume collapses after day 16 → score distribution shifts daily without concept drift.

## 2026-11-16 23:50 — Experiments launched
- H1 grid (720 runs: 18 triggers × {no-drift, m=50/100/200} × 10 seeds, d=0) running in background
  → experiments/H1_detector_comparison/results/h1_*.csv
- Queued behind it (experiments/run_pipeline.sh, log experiments/pipeline.log):
  H2 feature-ablation retrains → H5 IEEE-CIS (13 triggers × 5 seeds × d∈{0,1,2}) → H3 label delay (d∈{1,2,3}).
- Protocols H1, H2, H3, H5 were written before any of these ran (file mtimes precede result files).
  Git protocol commits NOT made: waiting for the user's OK to commit.
- Paper v2 skeleton: paper/v2/main.tex (IEEEtran), verified bibliography (22 entries via CrossRef/doi.org,
  8 manual with sources noted). Compiles with tectonic; results sections pending.
