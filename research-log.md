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

## 2026-11-17 00:20 — Paused at user's request
- Stopped all experiment processes. H1: 44/720 runs saved (results consistent: summary == window files).
- Bug found and fixed: summary rows had two schemas (no-drift rows lacked delay/missed), which broke the
  appended CSV. src/stream_runner.py now always writes delay/missed; existing 44 rows repaired
  (backup: h1_summary.broken_backup.csv).
- run_pipeline.sh now starts/resumes H1 itself, then H2 → H5 → H3. Resume with: bash experiments/run_pipeline.sh

## 2026-11-17 13:15 — H1 complete (720/720) — outer loop cycle 1
- Results: experiments/H1_detector_comparison/analysis.md. Headline: fraud-class triggers dominate
  overall-error detectors; OURS = 0 FA, delay 0, recall 0.832 with 0.97 retrains vs daily retraining
  0.836 (p=0.12) with 17 retrains; tied with HDDM_A-fraud (p=0.35). DROP-only == OURS everywhere.
- Prediction 2 refuted (HDDM_A-fraud/ADWIN-fraud also have 0 FA). H4 (no forgetting) supported.
- Direction: DEEPEN — H1b (smaller windows: where does the z-test start to matter?), then H5, H3.
- Paper v2 updated with Results (Tables audit + H1, 3 figures), abstract, discussion, conclusion.
  H5/H3 subsections marked PENDING in red. 6 pages, compiles.

## 2026-11-17 14:00 — Pipeline started (H2 → H5 → H3), H1b pre-registered
- Smoke test of IEEE-CIS runner caught a bug: Periodic-2/-4 (H5 schedules) were missing from the
  trigger registry → added. All 13 H5 triggers then ran (~6–80 s per run).
- Side effect: H1's run.py defaulted to *all* registry triggers, so the pipeline's H1 resume step started
  80 unregistered PaySim runs (Periodic-2/-4). Stopped after 26; those rows moved to
  results/exploratory_periodic2_4_*.csv (EXPLORATORY, not part of H1). h1_summary/h1_windows verified
  identical to the committed versions and restored byte-for-byte. run.py now pins the 18 H1 triggers.
- H1b protocol written (experiments/H1b_small_windows/protocol.md) before any H1b result; runner gained
  window_hours (default 24 verified to reproduce H1 runs exactly). H1b queued after the pipeline.

## 2026-11-17 14:20 — H2 complete; H1b smoke test surprise
- H2: removing hour_of_day cuts AUC-PR 0.462 → 0.185 (−60%); removing dest_* cuts TRANSFER recall
  1.0 → 0.697. Both confirmatory predictions met (analysis: experiments/H2_artifact_ablation/analysis.md).
- H1b smoke test (EXPLORATORY, seed 0, 6 h windows, no drift): OURS raised 15 false alarms (15 retrains).
  Likely mechanism: recall depends on hour of day (H2), so sub-daily windows compare night vs day.
  Contradicts H1b prediction 2 in advance of the grid; grid will run unchanged as pre-registered.
  Practical lesson candidate: windows must span the seasonal cycle, or use a seasonally matched reference.
- An earlier smoke test appeared hung (main thread in read()); a faulthandler dump showed it was
  training in worker threads — slow under CPU contention, not deadlocked.
- H5 (IEEE-CIS) grid running.

## 2026-11-17 15:00 — H5 complete, all runs stopped (user pause)
- H5 IEEE-CIS grid finished: 195/195 runs (13 triggers x 5 seeds x d in {0,1,2}), no duplicates. Not yet analysed or committed.
- Pipeline stopped before H3; H1b waiter stopped. Next session: analyse H5, then run H3 and H1b.

## 2026-11-17 — H5 analysed and written into the paper (outer loop cycle 2)
- experiments/H5_ieee_cis_real_drift/analysis.md. Predictions: (1) weakly supported (p=0.078),
  (2) refuted (OURS recovers 19% of Periodic-1's gain), (3) refuted (no false-alarm storms on IEEE-CIS),
  (4) refuted (periodic loses most under delay; all converge to static).
- Paper v2: new IEEE-CIS results subsection (Table III, Fig. 4), label-delay subsection (IEEE-CIS),
  H2 ablation in the audit, rewritten abstract/contributions/discussion/conclusion. 7 pages, compiles.
  Remaining red: PaySim H3 placeholder, repo URL.
- Direction: BROADEN — H3 (PaySim delay) and H1b (small windows) next; consider a "gated + periodic
  floor" hybrid trigger as a new hypothesis (H6) given the abrupt/gradual split.

## 2026-11-17 — H6 built (gradual-drift fixes), not yet run
- Diagnosis: OURS's rolling reference sinks with a slow decline ("boiling frog"); anchored reference shows
  6 weeks with >=10pp drop on IEEE-CIS static recall vs 3 with the rolling one.
- Protocol locked: experiments/H6_gradual_drift_fixes/protocol.md — ANCH (anchored ref), CUSUM-recall,
  HYBRID-k (OURS + periodic floor; k=7 PaySim, k=4 IEEE), PERSIST (5pp x 2 consecutive windows); pass criteria
  fixed in advance for both datasets.
- Implemented in src/detectors.py; runners now count HYBRID floor retrains separately (n_floor, column floor).
  Unit check on synthetic series: OURS & PERSIST miss a -2pp/window decline; ANCH & CUSUM catch it; all
  catch an abrupt drop (PERSIST one window late). Smoke tests: OURS reproduces H1 (PaySim) and H5 (IEEE) exactly;
  all four variants run on both datasets. Run script: experiments/H6_gradual_drift_fixes/code/run.sh.

## 2026-11-17 16:45 — H6 complete (220 runs): all four variants FAIL the locked criteria
- experiments/H6_gradual_drift_fixes/analysis.md. ANCH/CUSUM pass PaySim, fail IEEE (+0.0105 < 0.0225).
  HYBRID fails both (PaySim miss 40%); PERSIST fails both.
- Mechanism confirmed for HYBRID misses: floor retrain 1-2 windows before onset in 12/12 misses, 0/18 hits.
- Direction: PIVOT the gradual-drift question from trigger timing to retrain content (H7 candidate).

## 2026-11-17 — H6 added to paper v2
- New subsection "Can the trigger be fixed for gradual drift?" (Sec. VI-E): Table IV (pre-registered criteria,
  none passes), Fig. 5 (IEEE gain vs retrains: all triggers lie near the schedule curve), post-retrain blind spot.
- Abstract rewritten to 234 words (was 307); contributions, discussion and conclusion amended (floor must not
  reset the gate's reference). Paper is 8 pages; remaining red items: PaySim H3 placeholder, repo URL.

## 2026-11-17 — Data manifest stored (data/)
- src/build_data_manifest.py writes data/: raw-data SHA-256s, PaySim split + 17 test windows, 10 seed patterns + all 31,500 injected fraud rows, IEEE-CIS 26 weekly windows, feature sets, experiment registry; data/README.md describes the workflow.
- Verified: stored injected rows reproduce H1 static recall on injected fraud in all 270 drift windows.
- Found and fixed: paper said 205 IEEE-CIS features; actual model input is 203 (205 counted isFraud/week).
- Noted: seed draw gave 8 transfer-ring vs 2 fake-merchant patterns — state in paper.

## 2026-11-21 — H7 built (multi-window retraining); H3/H1b ready; paper note
- Paper: stated the 8:2 transfer-ring vs fake-merchant imbalance across seeds (datasets + limitation (i)).
- H7 protocol locked (experiments/H7_multiwindow_retraining/protocol.md): retrain on the last N labelled windows,
  N in {2, 4, all}; OURS / Periodic-4|7 / Periodic-1; IEEE d in {0,2}, PaySim d=0; same pass bar as H6.
- Runners: train_windows option (default 1 reproduces H5 and H1 runs exactly — checked on OURS and Periodic-4).
  Smoke tests run on both datasets (single seed, not interpreted). Resume-key bug in the H7 script found and
  fixed before any run (key now includes train_windows; self-tested).
- experiments/run_remaining.sh runs H7 -> H3 -> H1b. Not started: laptop on battery (58%).

## 2026-11-22 02:20 — H7 complete (450 runs): PASSES at N = all
- experiments/H7_multiwindow_retraining/analysis.md. OURS + every labelled window: IEEE gain +0.0255 (≥0.0225)
  at 2.0 retrains; PaySim 0 FA, delay 0, miss 0.033, recall 0.825 (bar 0.822, thin). N = 2 / 4 fail IEEE.
- Periodic-1 also gains (+0.045 → +0.068), so frequency still dominates; prediction 3 refuted.
- Caveat: recall at the frozen threshold falls with N (calibration shift) while AUC-PR rises.
- H3 (810 runs) started automatically at 02:21; H1b queued after it.

## 2026-11-22 03:50 — H3 complete (810 runs); H1b deferred
- experiments/H3_label_delay/analysis.md. All three predictions confirmed: OURS detects exactly d days after onset,
  recall falls −0.041/day (0.842 → 0.719); gap to Periodic-1 stays ≤ 0.003; OURS keeps 1 retrain vs 14–17.
- Paper v2: red PaySim H3 placeholder replaced in Sec. Label delay; limitation (iii) and conclusion updated. 8 pages.
- Pipeline stopped after H3 at the user's request; H1b not run (0 rows saved). Run later with
  `caffeinate -i .venv-research/bin/python experiments/H1b_small_windows/code/run.py --procs 5`.
- 2026-11-22: H7 added to paper v2 (new Sec. "Changing what each retrain learns", Table V; abstract 248 words,
  contributions, discussion, conclusion amended). 9 pages: only the last 3 references spill onto page 9.

## 2026-11-22 22:41 — H1b complete (360 runs) — all pre-registered grids done
- experiments/H1b_small_windows/analysis.md. Sub-daily windows: every recall trigger raises 3–30 false alarms per
  no-drift stream (OURS 15.3 at 6 h, 18.7 at 2 h). Cause (exploratory diagnosis): diurnal recall (≈1.0 night,
  ≈0.7 day; H2 hour artifact); 55–68% of alarms fire on the first day window. z-test matters only at 2 h
  (DROP-only 29.8 vs OURS 18.7, p<0.001). Predictions: 1 partly, 2 refuted, 3 confirmed, 4 refuted.
- Paper v2: small-window result added to the ablation paragraph; limitation (v) and conclusion updated. 9 pages
  (references spill onto p. 9). Progress-bar helper: experiments/progress.py.

## 2026-11-22 23:30 — H8 built (3-day windows on IEEE-CIS), launched
- User question: retrain every 3 days instead of weekly? PaySim already answers it (H1: Periodic-3 0.806 vs
  Periodic-7 0.717). IEEE-CIS needed new windows → H8 protocol locked (experiments/H8_three_day_retraining/protocol.md).
- ieee_data.days() + ieee_runner window_days option; window_days=7 reproduces H5 exactly (OURS, Periodic-4 seed 0).
- 135 runs: Periodic-1/2/4 + OURS x N in {1, all} + Static, 5 seeds, d in {0,2,5} windows. Protocol not yet committed.

## 2026-11-23 03:23 — H8 complete (135 runs): all five predictions confirmed
- experiments/H8_three_day_retraining/analysis.md. IEEE-CIS 3-day windows: retraining every 3 days beats every 6 days
  (weekly stand-in) by +0.012 AUC-PR at d=0 (p<0.001), with diminishing returns (gain ratio 1.39, not 2).
- Advantage needs fresh labels: +0.002 at 6-day delay, reverses at 15-day delay for N=1 (−0.002, p=0.002).
- N=all adds ~+0.035 to every schedule (3x the gain of halving the interval); recall at frozen threshold falls again.
- OURS: 3.6–4.6 alarms per 42 windows; still below the schedules on gradual drift. Paused once by the user (03:04).
- 2026-11-23: H8 added to paper v2 (new Sec. "Retraining more often than weekly", Table VI; abstract 248 words after
  trimming, discussion and conclusion amended). Still 9 pages; references now start spilling from [7].

## 2026-12-05 18:16 — H9 complete (360 runs): the recipe passes; it is the best of two simple strategies
- experiments/H9_recipe/analysis.md. RECIPE (gate + non-resetting floor + all windows + alert budget on IEEE) passes
  every locked bar: IEEE gain +0.0349 at 4.2 retrains (bar +0.0225 / ≤6), PaySim FA 0.1, delay 0, miss 0.033, recall 0.829.
- Ablations: floor that resets the reference misses 13/30 PaySim drifts (vs 1/30); newest-window retraining fails IEEE
  (+0.0184); on IEEE the recipe is statistically tied with Periodic-4 (all) (+0.0008, p=0.37) — the gate adds ~nothing there.
- Refuted: prediction 4 recall clause (budget lowers recall by 0.016) and prediction 5 (RECIPE is 4th by cost at R=1000).
- Amendment A1 (before the grid): alert budget applied on IEEE only (PaySim recall fell to 0.31 with a fixed budget).
- Break-even: RECIPE is cheaper than Periodic-1 once a retrain costs more than ≈3,300 (IEEE d=0).
- 2026-12-05: Paper v2 restructured around the recipe (H9). New title ("One Recipe for Abrupt and Gradual Drift Under
  Label Delay"), abstract (246 words), intro, contributions, Method Sec. IV-C "The recipe", Results Sec. VII-H with
  Table V, discussion, limitation (viii) and conclusion. Cut to keep 8 pages + references: PaySim audit table,
  timeline figure, 3-day table (numbers kept in text); long H1b paragraph condensed. Pre-restructure copy in scratchpad.
- 2026-12-07: Applied the three "playbook" rules to paper v2 (smaller claims, story framing, track choice): title now
  "A Pre-Registered Study of Triggers and a Recipe on Two Fraud Streams"; scope sentence in the intro (Random Forest, two
  public datasets, one simulated); Monday/Tuesday opening scenario; one-sentence story in Results. Cut the CD-rank
  figure and trimmed text to stay at 8 pages + references. Uncommitted.
