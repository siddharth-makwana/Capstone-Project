# DriftSentry — when should a fraud model retrain?

Code, pre-registered protocols, raw results and the paper for:

> **When Should a Fraud Model Retrain? A Pre-Registered Study of Triggers and a Recipe on Two Fraud Streams**
> ([paper/v2/main.pdf](paper/v2/main.pdf), source [paper/v2/main.tex](paper/v2/main.tex))

The study compares 18 retraining triggers for a Random Forest inside one replay-based retraining loop, on
PaySim (simulated, abrupt injected drift) and IEEE-CIS (real, gradual drift), and tests a combined
retraining recipe (gated recall trigger + scheduled retrain that keeps the trigger's reference + training on
all labelled windows + an alert budget). Scope: one model family, two public datasets, one of them simulated.

## Layout

| Path | What it holds |
|---|---|
| `src/` | Detectors (`detectors.py`), the two closed-loop runners (`stream_runner.py` PaySim, `ieee_runner.py` IEEE-CIS), data loaders, drift injection |
| `experiments/H*/` | One folder per experiment: `protocol.md` (written **before** the runs), `code/`, `results/` (raw per-run and per-window CSVs), `analysis.md` (results against the protocol's predictions) |
| `data/` | Data manifest: SHA-256 of the raw files, splits, windows, every injected fraud row, feature sets, experiment registry ([data/README.md](data/README.md)) |
| `paper/v2/` | Paper (IEEEtran), figures, bibliography |
| `research-log.md`, `findings.md`, `research-state.yaml` | Running log, findings and state of the research |
| `dashboard/` | The earlier deployed demo (v5 pipeline); not needed to reproduce the paper |
| `paper/`, notebooks, root `*.pkl` | Earlier project versions (v1–v4, interim report); stale, kept for history |

## Setup

Python 3.9, packages pinned in [requirements-research.txt](requirements-research.txt):

```bash
python3 -m venv .venv-research
.venv-research/bin/pip install -r requirements-research.txt
```

**Data (not stored in the repo).** Download both datasets and put the files in the repository root:

- PaySim: `PS_20174392719_1491204439457_log.csv` (Kaggle, "PaySim1" mobile-money simulator).
- IEEE-CIS: `train_transaction.csv.zip` from the Kaggle competition *IEEE-CIS Fraud Detection*
  (check the competition rules; the data may not be redistributed).

Check you hold the same files with `data/raw_data_checksums.csv`. The PaySim base model, its config and the
replay buffer are tracked (`model_v5_honest.pkl`, `model_v5_config.json`, `replay_buffer_v5.csv.gz`). Cached
features and the IEEE-CIS base model are built on first use into `data_cache/` (gitignored).

## Reproducing the experiments

All commands run from the repository root. Every grid is **resumable** (finished runs are skipped).

| Experiment | What | Runs | Command |
|---|---|---|---|
| H1 | 18 triggers, PaySim | 720 | `.venv-research/bin/python experiments/H1_detector_comparison/code/run.py --procs 5` |
| H2 | Artifact audit + feature ablation, PaySim | 4 | `.venv-research/bin/python experiments/H2_artifact_ablation/code/run.py --train` |
| H5 | Triggers on IEEE-CIS, label delay 0–2 | 195 | `.venv-research/bin/python experiments/H5_ieee_cis_real_drift/code/run.py --procs 5` |
| H6 | Four gradual-drift fixes | 220 | `bash experiments/H6_gradual_drift_fixes/code/run.sh` |
| H7 | Train on the last N labelled windows | 450 | `.venv-research/bin/python experiments/H7_multiwindow_retraining/code/run.py --procs 5` |
| H3 | Label delay, PaySim | 810 | see `experiments/run_remaining.sh` (H1 runner with `--out h3 --label-delay 1 2 3`) |
| H1b | 6 h and 2 h windows | 360 | `.venv-research/bin/python experiments/H1b_small_windows/code/run.py --procs 5` |
| H8 | 3-day windows, IEEE-CIS | 135 | `.venv-research/bin/python experiments/H8_three_day_retraining/code/run.py --procs 5` |
| H9 | The full recipe and its ablations | 360 | `.venv-research/bin/python experiments/H9_recipe/code/run.py --procs 5` |
| H10 | LightGBM and XGBoost, IEEE-CIS | 140 | `.venv-research/bin/python experiments/H10_model_families/code/run.py --procs 5` |
| H10 (ARF) | Online Adaptive Random Forest, IEEE-CIS | 20 | `.venv-research/bin/python experiments/H10_model_families/code/run_arf.py --full --procs 5` |
| H11 | Elliptic fitness gate (failed; no grid) | 5 | `.venv-research/bin/python experiments/H11_elliptic/code/gate.py` (needs the Elliptic files in `elliptic/`, see `data/raw_data_checksums.csv`) |

`bash experiments/run_pipeline.sh` and `bash experiments/run_remaining.sh` chain the first and second groups.
On a 10-core laptop each grid takes a few hours (H9 took about 2.7 hours with 5 processes). Seeds fix the
bootstrap, the injected pattern, the onset and the injected rows, so every trigger sees identical streams.
`experiments/progress.py [h1b|h8|h9|h10]` shows a live progress bar.

## Regenerating tables and figures

| Paper item | Source |
|---|---|
| Table I (related work) | Hand-written from the cited papers; no script |
| Table II (PaySim triggers), Fig. 1 (Pareto) | `experiments/H1_detector_comparison/code/analyze.py` |
| Table III (IEEE-CIS), Fig. 2 (weekly AUC-PR, label delay) | `experiments/H5_ieee_cis_real_drift/code/analyze.py` |
| Fig. 3 (gain vs retrains) | `experiments/H6_gradual_drift_fixes/code/figure.py` |
| 95% intervals in Tables III, V, VI | `experiments/ci_tables.py` (output in `experiments/ci_tables_output.txt`) |
| Table V (recipe), cost grid | `experiments/H9_recipe/code/analyse.py` (output saved in `results/h9_analysis_output.txt`) |
| Table VI (model families) | `experiments/H10_model_families/analyse.py` (output in `results/h10_analysis_output.txt`; the ARF numbers are in `analysis.md`) |
| Supplement S2 (3-day windows) | `experiments/H8_three_day_retraining/code/analyse.py` |
| Table IV (fixes), Supplement Table S1 (N windows), label-delay and small-window numbers | **No script yet.** The numbers are in each experiment's `analysis.md`, computed from `results/*.csv`. |

The supplement is `paper/v2/supplement.tex` (build it the same way).

Build the paper with `tectonic paper/v2/main.tex` (a LaTeX distribution also works).

## Pre-registration

Each experiment's `protocol.md` (hypothesis, grid, metrics, pass criteria, predictions) was committed before
its results, and `data/experiment_registry.csv` lists the protocol and results commits. Amendments are written
into the protocol before the grid they affect (e.g. H9, Amendment A1). IEEE-CIS was reused across H5–H9, so
it is not an untouched test set; this is stated in the paper.

## Known limitations

Random Forest throughout, plus LightGBM, XGBoost and one online learner on IEEE-CIS only (fixed, untuned settings); no third dataset passed its fitness check (Elliptic failed, see H11); PaySim is simulated and its drift is injected by us; the seeds are
bootstrap resamples of one time period; the cost comparison in H9 uses invented relative prices; labels are
assumed complete (no analyst-feedback bias). See the paper's Discussion and Limitations.

## Licence

No licence has been chosen yet; until one is added, all rights are reserved by the authors.
