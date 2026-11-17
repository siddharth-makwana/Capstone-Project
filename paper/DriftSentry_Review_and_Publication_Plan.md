# DriftSentry paper review and publication plan

Reviewed: `DriftSentry_IEEE_Conference_Paper_with_Fig1.pdf` (5 pages, Oct 23), checked against `DriftSentry_IEEE_Paper.tex`, `dashboard/backend/*.py`, `drift_detection_results.csv`, `retrain_log.csv` and the raw PaySim CSV.
Date: 2026-11-16

---

## 1. Verdict

**In its current form the paper would most likely be rejected at a peer-reviewed venue.** The engineering is solid and the leakage-awareness is a real strength. The problem is what a reviewer looks for: **novelty, a real benchmark, and baselines.** At the moment:

- The two "contributions" a reviewer will look at hardest already exist in the literature:
  - Testing recall with a two-proportion z-test is close to **STEPD** (2007) and **DDM-OCI** (2013).
  - The balance-column "leakage discovery" is **already documented on the PaySim Kaggle page**.
- The paper compares the method against **no other drift detectors and no other adaptation strategies**, only against "never retrain".
- The drift is **synthetic, injected at the feature level, and designed by the authors**, on a **synthetic dataset**. Both runs are **single runs**, with no error bars.
- It assumes **labels arrive immediately**. Fraud research since 2015 treats delayed labels as the central difficulty.

Fixing these is quite doable in 4–8 weeks, because the code already has most of the plumbing.

---

## 2. Critical problems (fix before submitting anywhere)

### 2.1 The novelty claim on the drift test is already taken
- The paper presents "a two-proportion z-test on fraud-class recall" as its detection idea.
- **STEPD** (Nishida & Yamauchi, 2007) already uses a test of equal proportions to compare recent accuracy against overall accuracy.
- **DDM-OCI** (Wang et al., IJCNN 2013) already monitors **minority-class recall** for drift in imbalanced streams.
- **LFR** (Wang & Abraham, 2015) monitors TPR, TNR, PPV and NPV together.
- Neither STEPD nor DDM-OCI is cited, so a reviewer who knows the area will flag this right away.
- **Fix:** cite all three. Reposition the test as a *class-conditional STEPD variant with a minimum-effect-size gate*, and show empirically that it beats them, for example with fewer false alarms at equal detection delay. That comparison is the paper.

### 2.2 The "principal empirical finding" (leakage) is already known
- The Kaggle PaySim documentation already says fraudulent transactions are annulled, so the four balance columns should not be used.
- Other papers (e.g., Deep Symbolic Classification, arXiv 2312.00586) note that `amount == oldbalanceOrg` almost perfectly separates fraud. In the raw CSV it holds for **97.8% of fraud and 0.00% of legit**.
- Calling this a "principal finding" will hurt credibility.
- **Fix:** keep it, cite those sources, and frame it as a *systematic leakage audit*. Then extend the audit, because you have **not finished removing simulator artifacts** (2.3).

### 2.3 Your "leakage-free" features still contain PaySim artifacts
These numbers come from the raw `PS_20174392719_1491204439457_log.csv`:

| Feature | Legit | Fraud | Why it's an artifact |
|---|---|---|---|
| `hour_of_day` (share of txns in hours 0–6) | **1.8%** | **28.7%** | PaySim injects fraud uniformly across every step, but legit traffic follows a daily cycle. Fraud rate by hour ranges 0.05%–22%. This is a timing artifact of the same kind as the balance columns you removed. |
| `dest_is_new` (TRANSFER to a recipient seen only once in the whole dataset) | **1.5%** | **54.5%** | PaySim creates fresh destination accounts for fraud. This is plausible "mule" behaviour, but it explains the **100% TRANSFER recall**, which a reviewer will find suspicious. |

- **Fix:** add a leakage-audit table, with per-feature univariate AUC and fraud/legit rates.
- Run an ablation with and without `hour_of_day` and `dest_*`.
- Say plainly which signals are simulator artifacts and which are plausibly real. This is also why you need a non-PaySim dataset (2.5).

### 2.4 The held-out "real stream" isn't a realistic stream
Fraud volume in PaySim is roughly constant (≈250–320 per day), but legit volume collapses after day 16:

| Days | Legit txns/day | Fraud rate/day |
|---|---|---|
| 5–16 | ~350k–450k | ~0.06% |
| 17–29 | 8k–57k | 0.4%–3.3% |
| 30 | 0 | **100% (all 272 txns are fraud)** |

- Your test period (windows 14–30) is mostly the collapsed part. Per-window precision swings from 0.04 to 1.0 because of this **prior/label shift**, not model behaviour.
- "Zero false alarms over 17 days" is measured on a period with severe label shift, and the recall-only detector cannot see that shift at all.
- **Fix:** describe this openly and report per-window precision and fraud rate.
- Better: use datasets with real temporal drift (2.5), or re-generate PaySim with the simulator so that drift is controlled.

### 2.5 One synthetic dataset is not enough
- Almost every published fraud-drift paper uses real or real-derived data, or several benchmarks. ROSFD (2025) uses 5 datasets.
- You already cleaned IEEE-CIS and did not use it. Add:
  - **BAF (Bank Account Fraud, NeurIPS 2022)**: 6 variants over 8 months, derived from real data with built-in temporal shift. This is the natural benchmark for this paper.
  - **IEEE-CIS**: about 6 months, chronological through `TransactionDT`, with real drift. You already have it cleaned.
  - **PaySim** with artifacts removed, kept as the controlled-injection testbed.
  - Optionally the ULB credit-card set, though it covers only 2 days, so it is weak for drift. A synthetic card simulator such as Sparkov or the Le Borgne/Bontempi handbook simulator would also work.

### 2.6 There are no baselines
Right now the only comparison is "never retrain". A reviewer expects the following.

**Detectors** on the same stream:
- DDM, EDDM, ADWIN (on the error stream), Page-Hinkley, HDDM-A/W, KSWIN, STEPD, DDM-OCI, LFR.
- All of these are in `river`, `capymoa` or `frouros`.

**Adaptation strategies:**
- Static model
- Periodic retrain (daily or weekly)
- Retrain every window, as an upper bound or oracle
- Your detector-triggered retrain
- Online learners such as Adaptive Random Forest and Hoeffding Adaptive Tree
- The Dal Pozzolo sliding-window ensemble

The claim you need to support is: **"comparable recovery to periodic retraining with N× fewer retrains" or "fewer false alarms than DDM-OCI/STEPD at equal delay."**

### 2.7 Labels are assumed to arrive immediately
- Your detector needs the window's true labels at window close. In practice fraud labels (chargebacks and investigations) arrive **days to months later**.
- PRODEM (ECML PKDD 2025) puts the delay at about 1–6 months, and Pereira et al. (2025) say several days to a few months.
- Dal Pozzolo (TNNLS 2018) adds that the only fast labels are **feedback on the model's own alerts**, which biases them.
- **Fix:** simulate a label delay *d* ∈ {0, 1, 3, 7, 14} days, plus alert-only fast feedback, and report how detection delay degrades as *d* grows.
- Optionally add a label-free early-warning signal, such as a shift in the score distribution (PSI/KS on model scores) or an uncertainty measure, that fires before the labels arrive.

### 2.8 The experimental design favours your method
- The injected scams are **sampled directly in feature space from uniform ranges** (`scam_patterns.py`: fan-in 2–7, hour 9–19, `dest_is_new=0`), and the same authors wrote the injector, the detector and the retrainer. A retrained RF learning a box in feature space is close to guaranteed.
- Injected fraud is **43–59% of the fraud in the drift windows** (468 vs 268, and 680 vs 280). Drifts this large are trivially detectable.
- Each result is **one run** (n = 1 per retrain). There are no seeds, no confidence intervals and no significance tests.
- **Fix:**
  - Inject at the **raw-transaction level** and recompute the features through the pipeline.
  - Vary **drift type** (abrupt, gradual, incremental, recurring), **magnitude** (5%–50% of fraud) and **onset point**.
  - Use **≥10 random seeds**, and report mean ± std or bootstrap CIs.
  - Include a drift that **raises false positives without lowering recall**. Your recall-only detector is blind to that case, so either show it or add a precision/FPR monitor.

### 2.9 "Catastrophic forgetting" is claimed but never measured
- It appears in the Index Terms and the method mentions replay, but you report only combined recall after a retrain.
- **Fix:** after each retrain, report recall **on the original fraud types alone** and on the new pattern alone.
- Ablate replay buffer size {0, 10k, 50k, 100k}, the oversampling factor {1, 2, 5, 10}, and retrain-on-window-only versus replay.
- Use Lebichot et al.'s (ESWA 2024) plasticity/stability matrix.

### 2.10 Only recall is reported after retraining
- Precision is in `retrain_log.csv` (0.216 → 0.337 and 0.760 → 0.823) but **not in the paper**. Add it.
- Also add AUC-PR per window, and **recall at a fixed FPR (e.g., 1% or 5%)**, which is BAF's standard metric. Fraud teams care about alert precision and investigator workload.
- At 17.2% precision, about 5 of every 6 alerts are false. Discuss what this means for operations.

---

## 3. Writing and presentation errors (quick fixes)

1. **Equation (1) is missing** in the conference PDF. Where it should be, the PDF prints "[Equation (1) not present in source document — see author's note]". This alone gets a desk reject. The `.tex` has the equation, so rebuild from the `.tex`.
2. **The third author has no email address.**
3. **Reference [7] is not a real citation.** It has no authors and no title ("Comparative studies on Random Forest, XGBoost, and SMOTE…"). It and [10] (scikit-learn) are **never cited in the text**.
4. "Gavalà" should be **Gavaldà**.
5. The offline evaluation says "17 windows" and then "window 20" and "window 25". Explain that windows are indexed by PaySim day (14–30).
6. The **abstract mixes offline and live numbers** ("0.44–0.65 → 0.89–0.95"). The offline runs were 0.44 → 0.89 and 0.61 → 0.91; the live runs were 0.16 → 0.90 and 0.65 → 0.95. Report them separately.
7. **The code differs from the text.** The paper says the retrained model uses the "same hyperparameters as the base model" (300 trees), but `drift.retrain()` defaults to `n_estimators=200`.
8. The paper says RF and XGBoost were compared with 5-fold time-series CV, but **no XGBoost numbers are shown**. Add a table or remove the claim.
9. The live demo inflates the fraud rate to **20%**. Report it as a system demo, not as evidence.
10. Section VI ("differ from the original project plan", "Docker was not implemented") reads like a capstone report. Remove it. Reviewers don't care about the project plan.
11. Cut the engineering detail (Supabase, connection pool, writer thread, SecureBank demo) to two sentences, or move it to a "system" figure.
12. "Retraining in under 1 s" doesn't support any claim. Report it in a cost table with the number of retrains.
13. **Only 10 references**, most from before 2019. Published papers in this area cite 25–45, including 2022–2025 work.
14. "Explainable AI" is in the keywords, but SHAP is never evaluated. Either drop it or add one figure with a case study.
15. The "detects within one window" statement needs a defined **detection delay** metric, with the window size stated in transactions and in time.

---

## 4. Literature survey (17 related works)

> Note: I reviewed these through their abstracts, publisher pages and preprint summaries, not full PDFs. Check the details when you read them.

| # | Paper | Approach | What it doesn't do (the gap we can claim) |
|---|---|---|---|
| 1 | Dal Pozzolo et al., *Credit card fraud detection and concept-drift adaptation with delayed supervised information*, IJCNN 2015 | Sliding-window and ensemble learners with delayed labels on real card data | No explicit statistical drift trigger. Updates on a fixed schedule. Proprietary data. |
| 2 | Dal Pozzolo et al., *Credit card fraud detection: a realistic modeling and a novel learning strategy*, IEEE TNNLS 2018 | Models alert-feedback interaction. Trains one classifier on feedback and one on delayed labels, then aggregates. Precision-of-alerts metric. | Doesn't detect *when* to adapt. Data is not public, so it can't be reproduced. |
| 3 | Gama et al., *A survey on concept drift adaptation*, ACM CSUR 2014 | Taxonomy of drift and adaptation | General survey, not fraud-specific |
| 4 | Bifet & Gavaldà, *ADWIN*, SDM 2007 | Adaptive window with statistical bounds | Monitors overall error, so it is insensitive to minority-class drift under heavy imbalance |
| 5 | Nishida & Yamauchi, *STEPD*, Discovery Science 2007 | Test of equal proportions on recent vs overall accuracy | Uses accuracy, so it is blind to fraud-class drift. **Closest prior method to yours.** |
| 6 | Wang et al., *DDM-OCI*, IJCNN 2013 | DDM-style detection on **minority-class recall** | Many false alarms because its statistic doesn't follow the assumed distribution. No retraining or forgetting study. |
| 7 | Wang, Minku & Yao, *A systematic study of online class imbalance learning with concept drift*, IEEE TNNLS 2018 | Compares DDM-OCI, LFR and PAUC-PH; studies p(y), p(x\|y) and p(y\|x) drifts | Finds detectors fail on p(x\|y) drift. Synthetic data, not fraud. |
| 8 | Gomes et al., *Adaptive Random Forests*, Machine Learning 2017 | Online RF with per-tree ADWIN detectors and background trees | Not imbalance-aware, and fraud is not tested. **Use it as a baseline.** |
| 9 | Lebichot et al., *Incremental learning strategies for credit card fraud detection*, IJDSA 2021 | Incremental, ensemble and transfer learning (DTEL-like) on Worldline data | Scheduled updates with no drift trigger. Proprietary data. |
| 10 | Lebichot et al., *Assessment of catastrophic forgetting in continual credit card fraud detection*, ESWA 2024 | Measures forgetting (replay, EWC, fine-tuning); plasticity/stability matrix | No drift-triggered retraining. Proprietary data. |
| 11 | Jesus et al., *Turning the Tables (BAF dataset)*, NeurIPS 2022 D&B | Public real-derived fraud suite with temporal shift and bias variants | A benchmark only, with no drift-adaptation method. **Use it as your main dataset.** |
| 12 | Grover et al., *Fraud Dataset Benchmark (FDB)*, Amazon 2022 | Standardised public fraud datasets and loaders | Static splits only, with no streaming or drift protocol |
| 13 | Pinto, Sampaio & Bizarro, *SAMM: Automatic Model Monitoring for Data Streams*, KDD-W 2019 | Label-free streaming monitor with explained alarms | Unsupervised only. Doesn't adapt or retrain. |
| 14 | Sethi et al., *PRODEM: Proactive Detection of Model Degradation … Delayed Labels*, ECML PKDD 2025 | Meta-model predicts where the deployed fraud model errs, before labels arrive; also catches FPR rises | Detection only, with no adaptation loop. Proprietary data. |
| 15 | Pereira et al., *Evaluating Transfer Learning on Real-World Data Streams (fraud)*, ECML PKDD 2025 | Framework that simulates time-dependent covariate and concept shift with realistic label availability; uses BAF | Studies transfer learning, not drift detection |
| 16 | Bayram et al., *From concept drift to model degradation*, Knowledge-Based Systems 2022 | Survey and taxonomy of **performance-aware** detectors | Survey only. Useful for positioning your detector category. |
| 17 | Aguiar, Krawczyk & Cano, *Survey on learning from imbalanced data streams*, Machine Learning 2023 | 24 algorithms on 515 imbalanced drifting streams, with a reproducible framework | Not fraud-specific. **Copy its evaluation protocol.** |
| (+) | ROSFD, arXiv 2504.10229 (2025) | DDM, EDDM or ADWIN plus incremental retraining; ARF best on 5 fraud datasets | A direct competitor: shows the baseline set and dataset count reviewers expect |
| (+) | Souza et al., *Challenges in benchmarking stream learning with real-world data*, DMKD 2020 | Temporal-dependence pitfalls; Kappa-Temporal | Explains why naive prequential evaluation can mislead |
| (+) | Kapoor & Narayanan, *Leakage and the reproducibility crisis*, Patterns 2023 | Leakage taxonomy and model info sheets | Cite it for your leakage audit |

### The gap DriftSentry can honestly claim
Across these papers, no single work combines all four of the following:
- **(a)** class-conditional, statistically gated drift detection
- **(b)** realistic label delay and alert feedback
- **(c)** forgetting-aware replay retraining that is measured for plasticity and stability
- **(d)** evaluation on **public**, reproducible fraud benchmarks with real temporal shift (BAF and IEEE-CIS)

Papers 1, 2, 9, 10 and 14 use proprietary data. Papers 5–8 are not fraud-specific. Papers 11–13 don't adapt. **That combination, made fully reproducible on public data, is a defensible contribution.**

---

## 5. Five papers to read yourself (and what to take from each)

**1. Dal Pozzolo et al., IEEE TNNLS 2018: "Credit card fraud detection: a realistic modeling and a novel learning strategy"**
- *Missing:* when to adapt (no drift trigger), and public data.
- *Implement:*
  - A label-delay simulator: delayed labels for all transactions plus fast labels only for alerted ones.
  - Precision@k (k = daily investigator budget) as a headline metric.
  - Their feedback/delayed two-classifier scheme as a baseline.

**2. Wang, Minku & Yao, IEEE TNNLS 2018: "A systematic study of online class imbalance learning with concept drift"**
- *Missing:* fraud data. They also find that minority-recall detectors raise many false alarms and miss p(x|y) drift.
- *Implement:*
  - Benchmark your z-test against DDM-OCI and LFR.
  - Label your injected drifts by type (p(y), p(x|y), p(y|x)).
  - Show your effect-size gate reduces the false alarms they report. This is your novelty argument.

**3. Lebichot et al., Expert Systems with Applications 2024: "Assessment of catastrophic forgetting in continual credit card fraud detection"**
- *Missing:* drift-triggered retraining, since their updates are scheduled. Data is proprietary.
- *Implement:*
  - Their plasticity/stability matrix.
  - Recall on old versus new fraud after each retrain.
  - Ablations of replay size and oversampling factor.
  - This turns "forgetting-aware" from a claim into a result.

**4. Jesus et al., NeurIPS 2022 Datasets & Benchmarks: "Turning the Tables: Biased, Imbalanced, Dynamic Tabular Datasets for ML Evaluation" (BAF)**
- *Missing:* any drift-adaptation method.
- *Implement:*
  - Use BAF's 8 monthly periods as a real-shift stream (train on months 0–2, stream months 3–7).
  - Report **recall at 5% FPR**, their standard metric.
  - Optionally report fairness (FPR parity by age group) before and after retraining. That is an angle nobody has covered for drift retraining.

**5. Sethi et al., ECML PKDD 2025: "Proactive Detection of Model Degradation in Financial Fraud Prediction with Delayed Labels" (PRODEM)**
- *Missing:* any adaptation once degradation is detected. Data is proprietary.
- *Implement:* a two-stage monitor:
  - **(i)** a label-free early warning (score-distribution shift, or a small error-predictor meta-model)
  - **(ii)** your recall z-test confirming once delayed labels arrive, which then triggers the replay retrain

  This combines their work with yours and is a strong framing for an ECML PKDD ADS or ICAIF submission.

Read in this order: **3 → 2 → 4 → 1 → 5.** Paper 3 is closest to your system; paper 5 is the most recent.

---

## 6. What published papers in this area include

From the papers above, especially #2, #7, #10, #11, #14, #15 and #17:

### Datasets section
- ≥2–3 datasets, at least one with **real** temporal shift (BAF, IEEE-CIS).
- A table per dataset: #transactions, #fraud, fraud %, time span, #features, how it is split.
- Chronological split; window size in time *and* in transactions; how many windows.
- How labels and label delay are simulated.
- The leakage or artifact audit, with the features removed and why.

### Method section
- A formal problem definition: stream (x_t, y_t), label delay d, window W, and the drift types p(y), p(x|y) and p(y|x).
- An algorithm box (pseudo-code) for detect, retrain and validate.
- The detector equation, and the assumptions it relies on (independence, normal approximation valid when n·p ≥ 5).
- Every hyperparameter with how it was chosen. Use a validation stream, never the test stream.

### Baselines (minimum set)
- Static model, periodic retrain, and retrain-every-window (upper bound).
- DDM, EDDM, ADWIN, Page-Hinkley, HDDM, KSWIN, STEPD and DDM-OCI (via `river`, `capymoa` or `frouros`).
- Adaptive Random Forest and Hoeffding Adaptive Tree.
- Optionally the Dal Pozzolo sliding-window ensemble.

### Metrics
- **Detection:** true detections, false alarms, missed detections, mean detection delay (in windows and in transactions), and false alarms per 1,000 windows.
- **Classification (prequential, per window and averaged):** AUC-PR, recall at fixed FPR, precision@k, F1/G-mean. Don't use accuracy or ROC-AUC alone.
- **Adaptation:** recovery time, area under the recall curve after drift, # retrains (cost), and training time.
- **Forgetting:** old-pattern recall after retraining (plasticity/stability, or BWT).

### Statistical rigour
- ≥10 seeds per configuration, varying the drift onset, magnitude and seed.
- Mean ± std, or 95% bootstrap CIs.
- Wilcoxon signed-rank for pairs. Friedman plus Nemenyi post-hoc with a **critical-difference diagram** across datasets and methods (Demšar, JMLR 2006).

### Ablations and sensitivity
- z threshold {1.64, 2.33, 3.09}, MIN_DROP {0, 0.05, 0.10, 0.20}, reference windows {1, 3, 5}, window size.
- Replay size, oversampling factor, and replay vs no replay.
- Label delay d.
- Features with and without the suspected artifacts.

### Reproducibility (increasingly required)
- A public GitHub repo with exact commands, seeds, environment file and a Dockerfile.
- Public datasets only for the headline results.
- A limitations section: synthetic injection, simulator artifacts, the cost of label delay.

### Figures that work well
1. System or loop diagram.
2. Recall and AUC-PR over time for all methods, with drift onsets marked.
3. A detector comparison table (delay, false alarms, misses).
4. A CD diagram.
5. A plasticity/stability matrix.
6. A sensitivity heat-map of z vs MIN_DROP.

---

## 7. Concrete 6-week plan

| Week | Work |
|---|---|
| 1 | Fix every item in Section 3. Run the leakage/artifact audit (hour, dest_*). Add BAF loading and windowing (monthly or weekly windows). |
| 2 | Wire `river` or `capymoa` detectors and ARF into `offline_drift_experiment.py` as plug-in detectors and adaptors. Add the periodic and oracle retrain baselines. |
| 3 | Move the drift injector to the raw-transaction level. Generate drift types × magnitudes × onsets. Use ≥10 seeds. |
| 4 | Add label-delay simulation (d ∈ {0, 1, 3, 7, 14} days) and alert-only fast feedback. Add an optional score-distribution early warning. |
| 5 | Run everything on PaySim, BAF and IEEE-CIS. Produce the tables, CD diagram and ablations. Run the forgetting analysis. |
| 6 | Rewrite: new intro and contributions, 30+ references, related-work table, formal problem, algorithm box, results, limitations. Release the code. |

### Suggested repositioned title and contributions
*"Class-conditional, statistically gated drift detection with forgetting-aware replay retraining for fraud streams under label delay: a reproducible benchmark"*

1. A class-conditional, effect-size-gated proportion test, compared against 8+ detectors on 3 datasets.
2. A replay retraining loop with measured plasticity and stability.
3. A study of how label delay affects detection delay and recovery.
4. A leakage and artifact audit of PaySim, with a corrected feature set.
5. An open-source end-to-end system.

---

## 8. Where to submit

| Tier | Venue | Fit |
|---|---|---|
| Strong (after the full plan) | **ECML PKDD Applied Data Science track** | PRODEM and the Feedzai transfer-learning paper both appeared here in 2025 |
| Strong | **ACM ICAIF** (AI in Finance) | 8 pages, ACM format, double-blind. The 2026 deadline (Aug 9) has passed, so target 2027. |
| Journal | **Expert Systems with Applications**, **Int. J. Data Science & Analytics**, **IEEE Access** | Lebichot published in ESWA (2024) and IJDSA (2021). IEEE Access is faster but needs the same rigour. |
| Realistic for a first paper | An IEEE-sponsored, Xplore-indexed conference (e.g., IEEE INDICON or similar) | Fixing Section 3, adding baselines, and adding BAF or IEEE-CIS with seeds is probably enough |

Check each venue's current call for papers. Deadlines and formats change every year.

---

## Sources
- DDM-OCI / Wang et al. 2013: https://minkull.github.io/publications/IJCNN2013.pdf
- Wang, Minku & Yao TNNLS 2018: https://arxiv.org/pdf/1703.06683
- Dal Pozzolo TNNLS 2018: https://boracchi.faculty.polimi.it/docs/2017_FraudsTNNLS.pdf
- Dal Pozzolo IJCNN 2015: https://ieeexplore.ieee.org/document/7280527/
- BAF / Jesus et al. NeurIPS 2022: https://arxiv.org/pdf/2211.13358.pdf
- Lebichot et al. IJDSA 2021: https://link.springer.com/article/10.1007/s41060-021-00258-0
- Lebichot et al. ESWA 2024 (preprint): https://dipot.ulb.ac.be/dspace/bitstream/2013/370795/3/preproofs-main.pdf
- STEPD (CapyMOA docs): https://capymoa.org/api/modules/capymoa.drift.detectors.STEPD.html
- Bayram et al. 2022: https://arxiv.org/abs/2203.11070
- Aguiar, Krawczyk & Cano 2023: https://arxiv.org/pdf/2204.03719
- Gomes et al. ARF 2017: https://mlanthology.org/mlj/2017/gomes2017mlj-adaptive
- SAMM / Pinto et al. 2019: https://arxiv.org/pdf/1908.04240
- PRODEM / Sethi et al. ECML PKDD 2025: https://mlanthology.org/ecmlpkdd/2025/sethi2025ecmlpkdd-proactive
- Pereira et al. ECML PKDD 2025: https://arxiv.org/abs/2508.02702v1
- FDB / Grover et al. 2022: https://arxiv.org/pdf/2208.14417
- ROSFD 2025: https://arxiv.org/abs/2504.10229
- Souza et al. DMKD 2020: https://arxiv.org/pdf/2005.00113
- Kapoor & Narayanan 2023: https://pmc.ncbi.nlm.nih.gov/articles/PMC10499856
- Demšar JMLR 2006: https://www.jmlr.org/papers/v7/demsar06a.html
- PaySim leakage notes: https://arxiv.org/pdf/2312.00586 , https://github.com/BBQtime/Synthetic-Financial-Datasets-For-Fraud-Detection
- ICAIF 2026 CFP info: https://www.myhuiban.com/conference/3671?lang=en-us
