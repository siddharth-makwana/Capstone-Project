# H6 — Analysis: gradual-drift fixes (220 runs, completed 2026-11-17)

60 IEEE-CIS runs (4 variants × 5 seeds × d ∈ {0,1,2}) + 160 PaySim runs (4 variants × 40 H1 scenarios),
paired with H5/H1 baselines (same seeds). Tables: results/h6_ieee_table.csv, results/h6_paysim_table.csv.

## Verdict against the locked pass criteria: NO VARIANT PASSES

| Variant | IEEE gain (≥0.0225) | IEEE retrains (≤6) | PaySim alarms/no-drift (≤0.5) | delay (≤0.5) | miss (≤0.05) | recall (≥0.822) | Result |
|---|---|---|---|---|---|---|---|
| ANCH | +0.0105 ✗ | 1.8 ✓ | 0.0 ✓ | 0.20 ✓ | 0.03 ✓ | 0.834 ✓ | **FAIL** (IEEE) |
| CUSUM-recall | +0.0106 ✗ | 2.0 ✓ | 0.0 ✓ | 0.47 ✓ | 0.00 ✓ | 0.829 ✓ | **FAIL** (IEEE) |
| HYBRID (k=4 / k=7) | +0.0178 ✗ | 4.0 ✓ | 0.1 ✓ | 0.00 ✓ | **0.40 ✗** | **0.774 ✗** | **FAIL** (both) |
| PERSIST | +0.0034 ✗ | 1.2 ✓ | 0.0 ✓ | **0.90 ✗** | 0.03 ✓ | **0.801 ✗** | **FAIL** (both) |
| *ref: OURS* | +0.0084 | 1.4 | 0.0 | 0.00 | 0.03 | 0.832 | — |
| *ref: Periodic-4 (IEEE)* | +0.0178 | 4.0 | — | — | — | — | — |
| *ref: Periodic-1 (IEEE)* | +0.0450 | 18 | — | — | — | — | — |

Paired vs OURS on IEEE-CIS (d = 0): ANCH +0.002 (p = 0.16), CUSUM +0.002 (p = 0.16), HYBRID-4 +0.009
(p = 0.003; identical to Periodic-4), PERSIST −0.005 (p = 0.15).

## Predictions vs outcome (CONFIRMATORY)
1. ANCH passes PaySim — CONFIRMED (0 FA, delay 0.2, recall 0.834). ANCH ≥ +0.015 on IEEE — REFUTED (+0.0105).
2. CUSUM ≈ ANCH on IEEE with slightly more retrains — CONFIRMED (+0.0106, 2.0 vs 1.8).
3. HYBRID-4 ≈ +0.02 at ≈ 5 retrains — roughly CONFIRMED (+0.018, 4.0); passes PaySim — REFUTED (40% misses).
4. PERSIST fails IEEE — CONFIRMED; "mostly adds PaySim false alarms" — REFUTED (0 FA; it is slower instead).

## What we learned
1. **Anchoring is safe but small.** An anchored reference costs nothing on abrupt drift (PaySim unchanged)
   and adds +25% gain on IEEE-CIS (n.s., p = 0.16). The boiling-frog diagnosis was right in direction but
   explains only a small part of the gap.
2. **Under gradual drift, frequency dominates timing.** Across all IEEE-CIS triggers (H5 + H6), the gain is
   roughly a function of how many retrains happen: 1.4 → +0.008, 1.8–2.0 → +0.011, 4 → +0.018, 6.8 → +0.024,
   9 → +0.032, 18 → +0.045. Smart triggers sit slightly *above* the periodic line when retrains are scarce
   (OURS 0.006 per retrain vs ≈ 0.0045 for Periodic-4), but no trigger reaches half of weekly retraining's gain
   without retraining often. The pass criterion effectively demanded ~1.5× periodic efficiency at 6 retrains,
   which nothing achieved.
3. **NEW failure mode: the post-retrain blind spot (EXPLORATORY, mechanism confirmed).** HYBRID-7 missed 12/30
   PaySim drifts; all 12 had a floor retrain 1–2 windows before onset and none of the 18 others did (perfect
   separation). After any retrain the gate spends 2 windows building a new reference; drift that starts inside
   that warm-up contaminates the reference, the drop is never seen, and recovery waits for the next floor
   (7 days). This affects every reset-based detector, including OURS after its own retrains; periodic floors
   make it frequent. Fix candidate: do not re-anchor on a scheduled retrain, or validate the new reference
   against the pre-retrain level and fire if it is lower.
4. **PERSIST**: the lower gate does not create false alarms on PaySim but waits a window longer; with a
   rolling reference it is the worst variant on gradual drift.

## Implications for the paper
- Keep the honest message: the gated trigger is the right tool for abrupt drift; for gradual drift a
  schedule is needed, and timing intelligence adds only modest per-retrain efficiency.
- A periodic floor must not reset the gate's reference — otherwise it creates blind spots.
- Next levers for gradual drift are about *what each retrain learns*, not *when it fires*: e.g. retrain on
  the last N labelled windows instead of only the newest one (each retrain here sees only 1 new week).
