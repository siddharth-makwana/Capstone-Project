"""95% confidence intervals for the IEEE-CIS gains quoted in the paper's tables.

Gain = AUC-PR minus the same seed's static AUC-PR, so each seed's gain is already a paired difference.
The interval is the t-interval of the mean over seeds (n-1 degrees of freedom; 4 for 5 seeds).
Reads only the released per-run summaries; run from the repo root:
    .venv-research/bin/python experiments/ci_tables.py > experiments/ci_tables_output.txt
"""
import os
import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.join(os.path.dirname(__file__))
H5 = f"{ROOT}/H5_ieee_cis_real_drift/results/h5_summary.csv"
H9 = f"{ROOT}/H9_recipe/results/h9_ieee_summary.csv"
H10 = f"{ROOT}/H10_model_families/results/h10_ieee_summary.csv"


def ci(x):
    x = np.asarray(x, float)
    n = len(x)
    h = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)
    return x.mean(), h, n


def show(df, keys, label):
    print(f"\n== {label}")
    df = df.assign(gain=df.auc_pr - df.static_auc_pr)
    for k, g in df.groupby(keys, sort=False):
        m, h, n = ci(g.sort_values("seed").gain)
        print(f"{str(k):45s} n={n}  gain {m:+.4f}  95% CI [{m - h:+.4f}, {m + h:+.4f}]  (half-width {h:.4f})")


def diff(df, key, a, b, label, **flt):
    d = df
    for c, v in flt.items():
        d = d[d[c] == v]
    x = d[d[key] == a].sort_values("seed").auc_pr.values
    y = d[d[key] == b].sort_values("seed").auc_pr.values
    m, h, n = ci(x - y)
    print(f"{label}: {a} - {b} = {m:+.4f}  95% CI [{m - h:+.4f}, {m + h:+.4f}]  ({int((x > y).sum())}/{n} seeds)")


h5 = pd.read_csv(H5)
show(h5, ["detector", "label_delay"], "Table II / label delay (H5, IEEE-CIS gain over static)")
h9 = pd.read_csv(H9)
show(h9, ["arm", "label_delay"], "Recipe table (H9, IEEE-CIS gain over static)")
h10 = pd.read_csv(H10)
show(h10, ["family", "arm", "label_delay"], "Families table (H10, IEEE-CIS gain over static)")

print("\n== Key paired contrasts (AUC-PR, paired by seed)")
for dl in (0, 2):
    diff(h9, "arm", "RECIPE", "Periodic-4", f"H9 RF d={dl}", label_delay=dl)
    diff(h9, "arm", "RECIPE", "-floor", f"H9 RF d={dl}", label_delay=dl)
for fam in sorted(h10.family.unique()):
    for dl in (0, 2):
        diff(h10, "arm", "RECIPE", "Periodic-4", f"H10 {fam} d={dl}", family=fam, label_delay=dl)
