"""H8 analysis: gain over static, paired tests, retrains/alarms (numbers quoted in analysis.md and the paper)."""
import os
import pandas as pd
from scipy import stats

RES = os.path.join(os.path.dirname(__file__), "..", "results")
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
s = pd.read_csv(f"{RES}/h8_summary.csv")
print("rows", len(s), "duplicate keys", s.duplicated(["detector", "seed", "label_delay", "train_windows"]).sum())
s["gain"] = s.auc_pr - s.static_auc_pr
print(s.groupby(["label_delay", "train_windows", "detector"]).agg(
    gain=("gain", "mean"), sd=("gain", "std"), retrains=("n_retrains", "mean"), alarms=("n_alarms", "mean"),
    recall=("recall", "mean")).round(4).to_string())


def g(det, d, n):
    return s[(s.detector == det) & (s.label_delay == d) & (s.train_windows == n)].sort_values("seed").gain.values


print("\nPeriodic-1 minus Periodic-2 (paired t-test, 5 seeds); ratio of gains")
for d in (0, 2, 5):
    for n in (1, 0):
        a, b = g("Periodic-1", d, n), g("Periodic-2", d, n)
        print(f"d={d} N={'all' if n == 0 else 1}: {(a - b).mean():+.4f} p={stats.ttest_rel(a, b).pvalue:.4f} ratio={a.mean() / b.mean():.2f}")
print("\nN=all minus N=1")
for det in ("Periodic-1", "Periodic-2", "Periodic-4", "OURS"):
    for d in (0, 2, 5):
        a, b = g(det, d, 0), g(det, d, 1)
        print(f"{det} d={d}: {(a - b).mean():+.4f} p={stats.ttest_rel(a, b).pvalue:.4f}")
print("\nGain kept at d=5 relative to d=0")
for det in ("Periodic-1", "Periodic-2", "Periodic-4", "OURS"):
    for n in (1, 0):
        print(f"{det} N={'all' if n == 0 else 1}: {g(det, 5, n).mean() / g(det, 0, n).mean():.2f}")
