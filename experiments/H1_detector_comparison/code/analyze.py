"""Aggregate H1 (and H3 when --out h3) results into tables, tests and figures."""
import argparse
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
GROUP = {
    "OURS": "ours", "OURS-z-only": "ours", "DROP-only": "ours",
    "DDM": "overall", "EDDM": "overall", "HDDM_A": "overall", "HDDM_W": "overall", "ADWIN": "overall",
    "PageHinkley": "overall", "DDM-fraud": "fraud", "ADWIN-fraud": "fraud", "HDDM_A-fraud": "fraud",
    "STEPD-fraud": "fraud", "KS-scores": "label-free", "Periodic-1": "schedule", "Periodic-3": "schedule",
    "Periodic-7": "schedule", "Static": "schedule",
}
COLORS = {"ours": "#D55E00", "overall": "#0072B2", "fraud": "#009E73", "label-free": "#CC79A7", "schedule": "#555555"}


def ms(x):
    x = pd.Series(x).dropna()
    return f"{x.mean():.3f} $\\pm$ {x.std():.3f}" if len(x) else "--"


def main(out, delay):
    s = pd.read_csv(os.path.join(RES, f"{out}_summary.csv"))
    s = s[s.label_delay == delay]
    drift = s[s.magnitude > 0].copy()
    nod = s[s.magnitude == 0]
    rows = []
    for det, g in drift.groupby("detector"):
        n0 = nod[nod.detector == det]
        rows.append({
            "detector": det, "group": GROUP[det], "runs": len(g),
            "fa_nodrift": n0.false_alarms.mean(), "fa_nodrift_any": (n0.false_alarms > 0).mean(),
            "fa_predrift": g.false_alarms.mean(), "miss_rate": g.missed.astype(float).mean(),
            "delay": g.delay.mean(), "recall_post": g.recall_post.mean(), "recall_post_sd": g.recall_post.std(),
            "precision_post": g.precision_post.mean(), "recall_real_post": g.recall_real_post.mean(),
            "static_recall_real_post": g.static_recall_real_post.mean(),
            "recall_injected_post": g.recall_injected_post.mean(), "retrains": g.n_retrains.mean(),
            "retrains_nodrift": n0.n_retrains.mean(),
        })
    t = pd.DataFrame(rows).sort_values(["group", "recall_post"], ascending=[True, False])
    t.to_csv(os.path.join(RES, f"{out}_d{delay}_table.csv"), index=False)

    by_mag = drift.groupby(["detector", "magnitude"]).agg(
        recall_post=("recall_post", "mean"), delay=("delay", "mean"),
        miss=("missed", "mean"), fa=("false_alarms", "mean"), retrains=("n_retrains", "mean")).reset_index()
    by_mag.to_csv(os.path.join(RES, f"{out}_d{delay}_by_magnitude.csv"), index=False)

    # paired tests vs OURS (paired on seed x magnitude)
    piv = drift.pivot_table(index=["seed", "magnitude"], columns="detector", values="recall_post")
    tests = []
    for det in piv.columns:
        if det == "OURS":
            continue
        d = (piv["OURS"] - piv[det]).dropna()
        p = stats.wilcoxon(d).pvalue if (d != 0).any() else 1.0
        tests.append({"detector": det, "mean_diff_ours_minus": d.mean(), "wilcoxon_p": p})
    pd.DataFrame(tests).to_csv(os.path.join(RES, f"{out}_d{delay}_wilcoxon_recall.csv"), index=False)

    # Friedman + Nemenyi CD on a cost-aware score: recall_post - 0.02 * retrains  (one retrain ~ 2pp recall)
    drift["utility"] = drift.recall_post - 0.02 * drift.n_retrains
    pu = drift.pivot_table(index=["seed", "magnitude"], columns="detector", values="utility").dropna()
    fr = stats.friedmanchisquare(*[pu[c] for c in pu.columns])
    ranks = pu.rank(axis=1, ascending=False).mean().sort_values()
    k, n = pu.shape[1], pu.shape[0]
    q = stats.studentized_range.ppf(0.95, k, np.inf) / np.sqrt(2)
    cd = q * np.sqrt(k * (k + 1) / (6 * n))
    with open(os.path.join(RES, f"{out}_d{delay}_friedman.txt"), "w") as f:
        f.write(f"utility = recall_post - 0.02*retrains\nFriedman chi2={fr.statistic:.2f} p={fr.pvalue:.2e} "
                f"k={k} n={n} CD(0.05)={cd:.3f}\n{ranks.round(2).to_string()}\n")

    os.makedirs(FIG, exist_ok=True)
    if delay == 0 and out == "h1":
        _pareto(t)
        _cd(ranks, cd)
        _timeline()
    print(t[["detector", "fa_nodrift", "fa_predrift", "miss_rate", "delay", "recall_post", "precision_post",
             "recall_real_post", "retrains"]].round(3).to_string(index=False))
    print(open(os.path.join(RES, f"{out}_d{delay}_friedman.txt")).read())
    print(pd.DataFrame(tests).round(4).to_string(index=False))


def _pareto(t):
    # x: retrains (symlog so 0..17 fits), y: post-onset recall; marker = trigger family,
    # hollow marker = raised >=1 false alarm per no-drift run on average.
    marks = {"ours": "o", "overall": "s", "fraud": "^", "label-free": "D", "schedule": "v"}
    # label only points with free space around them; Table II has every trigger
    label = {"OURS": (-14, 5), "Periodic-1": (-38, 3), "Static": (5, -1), "HDDM_W": (5, -2), "DDM": (-6, -10),
             "EDDM": (-8, -10), "Periodic-7": (5, -8), "HDDM_A": (5, 2)}
    fig, ax = plt.subplots(figsize=(3.5, 2.7))
    for _, r in t.iterrows():
        hollow = r.fa_nodrift >= 1
        ax.scatter(r.retrains, r.recall_post, s=26, marker=marks[r.group],
                   facecolor="white" if hollow else COLORS[r.group], edgecolor=COLORS[r.group],
                   linewidth=1.1, zorder=3)
        if r.detector in label:
            name = "Ours" if r.detector == "OURS" else r.detector
            ax.annotate(name, (r.retrains, r.recall_post), fontsize=5.5, xytext=label[r.detector],
                        textcoords="offset points")
    ax.set_xscale("symlog", linthresh=1)
    ax.set_xticks([0, 1, 2, 5, 10, 17])
    ax.set_xticklabels(["0", "1", "2", "5", "10", "17"])
    ax.set_xlabel("Retrains per run (mean, symlog)")
    ax.set_ylabel("Post-onset recall (mean)")
    for g in COLORS:
        ax.scatter([], [], marker=marks[g], color=COLORS[g], label=g, s=20)
    ax.scatter([], [], marker="o", facecolor="white", edgecolor="black", label="$\\geq$1 false alarm / run", s=20)
    ax.legend(fontsize=5.2, frameon=True, framealpha=0.9, loc="center left", bbox_to_anchor=(0.0, 0.42))
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "pareto_recall_retrains.pdf"))
    plt.close(fig)


def _cd(ranks, cd):
    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    y = np.arange(len(ranks))
    ax.barh(y, ranks.values, color=[COLORS[GROUP[d]] for d in ranks.index], height=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels(ranks.index, fontsize=6)
    ax.invert_yaxis()
    best = ranks.values[0]
    ax.axvspan(best, best + cd, color="#D55E00", alpha=0.12)
    ax.set_xlabel(f"Mean rank (lower is better); shaded = CD {cd:.2f}", fontsize=7)
    ax.tick_params(axis="x", labelsize=6)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "cd_ranks.pdf"))
    plt.close(fig)


def _timeline():
    w = pd.read_csv(os.path.join(RES, "h1_windows.csv.gz"))
    w = w[(w.label_delay == 0) & (w.magnitude == 200)]
    s = pd.read_csv(os.path.join(RES, "h1_summary.csv"))
    onset = s[(s.magnitude == 200)].groupby("seed").onset.first()
    seed = int(onset.index[onset == onset.min()][0])
    w = w[w.seed == seed]
    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    style = {"Static": ("#555555", "--"), "Periodic-1": ("#000000", ":"), "DDM": ("#0072B2", "-."),
             "OURS": ("#D55E00", "-")}
    for det, (c, ls) in style.items():
        d = w[w.detector == det].sort_values("window_id")
        ax.plot(d.window_id, d.recall, color=c, linestyle=ls, label=det, linewidth=1.2)
        a = d[d.retrained]
        ax.scatter(a.window_id, a.recall, color=c, marker="x", s=18, zorder=4)
    ax.axvline(onset[seed] - 0.5, color="#BB2821", alpha=0.4)
    ax.set_xlabel("Window (PaySim day)")
    ax.set_ylabel("Recall")
    ax.set_ylim(0, 1.02)
    ax.legend(fontsize=5.5, frameon=False, loc="lower left", ncol=2)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "timeline_seed.pdf"))
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="h1")
    ap.add_argument("--delay", type=int, default=0)
    a = ap.parse_args()
    main(a.out, a.delay)
