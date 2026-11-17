"""H5 analysis: tables, paired tests (5 seeds), efficiency, figures."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

HERE = os.path.dirname(__file__)
RES = os.path.join(HERE, "..", "results")
FIG = os.path.abspath(os.path.join(HERE, "..", "..", "..", "paper", "v2", "figures"))

s = pd.read_csv(os.path.join(RES, "h5_summary.csv"))
w = pd.read_csv(os.path.join(RES, "h5_weeks.csv.gz"))

rows, tests = [], []
for d, sd in s.groupby("label_delay"):
    piv = sd.pivot(index="seed", columns="detector", values="auc_pr")
    for det, g in sd.groupby("detector"):
        gain = piv[det] - piv["Static"]
        rows.append({"label_delay": d, "detector": det, "auc_pr": g.auc_pr.mean(), "auc_pr_sd": g.auc_pr.std(),
                     "gain_vs_static": gain.mean(), "recall": g.recall.mean(), "precision": g.precision.mean(),
                     "retrains": g.n_retrains.mean(),
                     "gain_per_retrain": gain.mean() / g.n_retrains.mean() if g.n_retrains.mean() else np.nan})
    for a, b in [("OURS", "Static"), ("Periodic-1", "OURS"), ("Periodic-4", "OURS"), ("STEPD-fraud", "OURS"),
                 ("OURS", "DDM"), ("OURS", "ADWIN")]:
        diff = piv[a] - piv[b]
        tests.append({"label_delay": d, "a": a, "b": b, "mean_diff": diff.mean(),
                      "paired_t_p": stats.ttest_rel(piv[a], piv[b]).pvalue,
                      "wilcoxon_p": stats.wilcoxon(diff).pvalue if (diff != 0).any() else 1.0,
                      "a_better_in_seeds": int((diff > 0).sum())})
t = pd.DataFrame(rows)
t.to_csv(os.path.join(RES, "h5_table.csv"), index=False)
pd.DataFrame(tests).to_csv(os.path.join(RES, "h5_tests.csv"), index=False)

st = w[(w.detector == "Static") & (w.label_delay == 0)].groupby("week").static_auc_pr.mean()
lr = stats.linregress(st.index, st.values)
with open(os.path.join(RES, "h5_static_trend.txt"), "w") as f:
    f.write(f"static weekly AUC-PR slope={lr.slope:.5f}/week p={lr.pvalue:.3f} first4={st.iloc[:4].mean():.3f} "
            f"last4={st.iloc[-4:].mean():.3f}\n")

# ---- figures
os.makedirs(FIG, exist_ok=True)
fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.5), gridspec_kw={"width_ratios": [1.6, 1]})
ax = axes[0]
style = {"Static": ("#555555", "--"), "Periodic-1": ("#000000", ":"), "STEPD-fraud": ("#009E73", "-."),
         "OURS": ("#D55E00", "-")}
for det, (c, ls) in style.items():
    d0 = w[(w.detector == det) & (w.label_delay == 0)].groupby("week").auc_pr.mean()
    ax.plot(d0.index, d0.values, color=c, linestyle=ls, linewidth=1.2, label="Ours" if det == "OURS" else det)
ax.set_xticks(range(8, 26, 2))
ax.set_xlabel("Week (IEEE-CIS)")
ax.set_ylabel("Weekly AUC-PR")
ax.legend(fontsize=6, frameon=False, ncol=2, loc="lower left")
ax.grid(alpha=0.3)
ax = axes[1]
for det, (c, ls) in style.items():
    if det == "Static":
        continue
    g = t[t.detector == det].sort_values("label_delay")
    ax.plot(g.label_delay, g.gain_vs_static, color=c, linestyle=ls, marker="o", markersize=3, linewidth=1.2)
ax.axhline(0, color="#555555", linewidth=0.8, linestyle="--")
ax.set_xticks([0, 1, 2])
ax.set_xlabel("Label delay (weeks)")
ax.set_ylabel("AUC-PR gain over static")
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "ieee_weekly_and_delay.pdf"))
plt.close(fig)

pd.set_option("display.width", 200)
print(t[t.label_delay == 0].sort_values("auc_pr", ascending=False).round(4).to_string(index=False))
print(pd.DataFrame(tests).round(4).to_string(index=False))
print(open(os.path.join(RES, "h5_static_trend.txt")).read())
