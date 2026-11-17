"""Figure for H6: IEEE-CIS AUC-PR gain over static vs retrains, all triggers (H5 + H6), d = 0."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
FIG = os.path.join(ROOT, "paper", "v2", "figures")
s = pd.concat([pd.read_csv(os.path.join(ROOT, "experiments/H5_ieee_cis_real_drift/results/h5_summary.csv")),
               pd.read_csv(os.path.join(ROOT, "experiments/H6_gradual_drift_fixes/results/h6_ieee_summary.csv"))])
s = s[s.label_delay == 0]
piv = s.pivot_table(index="seed", columns="detector", values="auc_pr")
gain = piv.sub(piv["Static"], axis=0).mean()
retr = s.groupby("detector").n_retrains.mean()
t = pd.DataFrame({"gain": gain, "retrains": retr}).drop(index=["Static"])

periodic = ["Periodic-4", "Periodic-2", "Periodic-1"]
fig, ax = plt.subplots(figsize=(3.5, 2.5))
px = [0] + [t.loc[p, "retrains"] for p in periodic]
py = [0] + [t.loc[p, "gain"] for p in periodic]
ax.plot(px, py, color="#555555", linestyle=":", marker="v", markersize=4, linewidth=1, label="schedules")
style = {"OURS": ("#D55E00", "o", "Ours"), "ANCH": ("#D55E00", "s", "ANCH"), "CUSUM-recall": ("#D55E00", "D", "CUSUM"),
         "PERSIST": ("#D55E00", "x", "PERSIST"), "HYBRID-4": ("#D55E00", "P", "HYBRID-4")}
for det, (c, m, lab) in style.items():
    ax.scatter(t.loc[det, "retrains"], t.loc[det, "gain"], color=c, marker=m, s=22, zorder=3, label=lab)
for det in ["STEPD-fraud", "DDM-fraud", "ADWIN-fraud", "KS-scores", "DDM", "ADWIN"]:
    ax.scatter(t.loc[det, "retrains"], t.loc[det, "gain"], color="#009E73" if "fraud" in det else "#0072B2",
               marker="^", s=16, zorder=2)
ax.scatter([], [], color="#009E73", marker="^", s=16, label="other detectors")
ax.annotate("weekly", (18, t.loc["Periodic-1", "gain"]), xytext=(-30, -3), textcoords="offset points", fontsize=6)
ax.set_xlabel("Retrains in 18 weeks (mean)")
ax.set_ylabel("AUC-PR gain over static")
ax.grid(alpha=0.3)
ax.legend(fontsize=5.5, frameon=False, loc="lower right", ncol=2)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "ieee_gain_vs_retrains.pdf"))
print(t.sort_values("retrains").round(4).to_string())
