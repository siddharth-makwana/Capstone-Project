# Literature survey (running)

Full annotated table, gaps and 5-paper reading list: `paper/DriftSentry_Review_and_Publication_Plan.md` §4–5.
Read via abstracts/publisher pages/preprint summaries on 2026-11-16 — verify details against full text before citing numbers.

| key | citation | relevance to DriftSentry |
|---|---|---|
| gama2004ddm | J. Gama, P. Medas, G. Castillo, P. Rodrigues, "Learning with drift detection," SBIA 2004 | DDM baseline |
| baena2006eddm | M. Baena-García et al., "Early drift detection method," IWKDDS 2006 | EDDM baseline |
| bifet2007adwin | A. Bifet, R. Gavaldà, "Learning from time-changing data with adaptive windowing," SDM 2007 | ADWIN baseline |
| nishida2007stepd | K. Nishida, K. Yamauchi, "Detecting concept drift using statistical testing," Discovery Science 2007, LNCS 4755, pp. 264–269 | STEPD — closest prior test |
| page1954ph | E. S. Page, "Continuous inspection schemes," Biometrika 41, 1954 | Page-Hinkley |
| frias2015hddm | I. Frías-Blanco et al., "Online and non-parametric drift detection methods based on Hoeffding's bounds," IEEE TKDE 27(3), 2015 | HDDM_A / HDDM_W |
| wang2013ddmoci | S. Wang, L. L. Minku, D. Ghezzi, D. Caltabiano, P. Tino, X. Yao, "Concept drift detection for online class imbalance learning," IJCNN 2013 | minority-recall detector |
| wang2018systematic | S. Wang, L. L. Minku, X. Yao, "A systematic study of online class imbalance learning with concept drift," IEEE TNNLS 29(10), 2018 | false alarms of minority detectors |
| gomes2017arf | H. M. Gomes et al., "Adaptive random forests for evolving data stream classification," Machine Learning 106, 2017 | ARF baseline (future) |
| dalpozzolo2015 | A. Dal Pozzolo et al., IJCNN 2015 | delayed labels |
| dalpozzolo2018 | A. Dal Pozzolo, G. Boracchi, O. Caelen, C. Alippi, G. Bontempi, "Credit card fraud detection: a realistic modeling and a novel learning strategy," IEEE TNNLS 29(8), 2018 | alert-feedback, label delay |
| lebichot2021 | B. Lebichot et al., "Incremental learning strategies for credit cards fraud detection," IJDSA 12, 2021 | scheduled updates |
| lebichot2024 | B. Lebichot et al., "Assessment of catastrophic forgetting in continual credit card fraud detection," ESWA, 2024 | forgetting metrics |
| jesus2022baf | S. Jesus et al., "Turning the tables: Biased, imbalanced, dynamic tabular datasets for ML evaluation," NeurIPS D&B 2022 | real-shift dataset |
| grover2022fdb | P. Grover et al., "Fraud dataset benchmark and applications," arXiv:2208.14417 | dataset list |
| pinto2019samm | F. Pinto, M. O. P. Sampaio, P. Bizarro, "Automatic model monitoring for data streams," arXiv:1908.04240 | label-free monitoring |
| sethi2025prodem | Sethi et al., "Proactive detection of model degradation in financial fraud prediction with delayed labels," ECML PKDD 2025 | label-free early warning |
| pereira2025 | R. R. Pereira et al., "Evaluating transfer learning methods on real-world data streams: a case study in financial fraud detection," ECML PKDD 2025 | label delay days–months |
| bayram2022 | F. Bayram, B. S. Ahmed, A. Kassler, "From concept drift to model degradation," Knowledge-Based Systems 245, 2022 | performance-aware detector taxonomy |
| aguiar2023 | G. Aguiar, B. Krawczyk, A. Cano, "A survey on learning from imbalanced data streams," Machine Learning, 2023 | evaluation protocol |
| souza2020 | V. Souza et al., "Challenges in benchmarking stream learning algorithms with real-world data," DMKD 34, 2020 | evaluation pitfalls |
| kapoor2023 | S. Kapoor, A. Narayanan, "Leakage and the reproducibility crisis in ML-based science," Patterns 4(9), 2023 | leakage taxonomy |
| demsar2006 | J. Demšar, "Statistical comparisons of classifiers over multiple data sets," JMLR 7, 2006 | statistical tests |
| montiel2021river | J. Montiel et al., "River: machine learning for streaming data in Python," JMLR 22, 2021 | detector implementations |
| rosfd2025 | ROSFD, arXiv:2504.10229, 2025 | competitor: DDM/EDDM/ADWIN + ARF on 5 fraud datasets |
