"""H9 analysis: locked criteria, ablations, paired tests, cost grid. Prints everything the analysis.md quotes."""
import os
import numpy as np
import pandas as pd
from scipy import stats

RES = os.path.join(os.path.dirname(__file__), "..", "results")
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
RS = [0, 100, 1000, 10000]
ARMS_I = ["RECIPE", "-floor", "-all", "-recal", "-keep", "Periodic-4", "Periodic-1", "OURS-N1"]
ARMS_P = ["RECIPE", "-floor", "-all", "-keep", "Periodic-7", "Periodic-1", "OURS-N1"]


def costs(summ, win, keys):
    w = win.groupby(["arm"] + keys).agg(nf=("n_fraud", "sum"), tp=("tp", "sum"), fl=("flagged", "sum")).reset_index()
    m = summ.merge(w, on=["arm"] + keys)
    for R in RS:
        m[f"cost_R{R}"] = 100 * (m.nf - m.tp) + 5 * m.fl + R * m.n_retrains
    return m


# ------------------------------------------------------------------ IEEE-CIS
si = pd.read_csv(f"{RES}/h9_ieee_summary.csv"); wi = pd.read_csv(f"{RES}/h9_ieee_windows.csv.gz")
print("IEEE rows", len(si), "dups", si.duplicated(["arm", "seed", "label_delay"]).sum())
si["gain"] = si.auc_pr - si.static_auc_pr
wi["share"] = wi.flagged / wi.n
ci = costs(si, wi, ["seed", "label_delay"])
share = wi.groupby(["arm", "label_delay"]).share.mean().rename("flag_share")
t = ci.groupby(["label_delay", "arm"]).agg(gain=("gain", "mean"), sd=("gain", "std"), retr=("n_retrains", "mean"),
        alarms=("n_alarms", "mean"), floor=("n_floor", "mean"), recall=("recall", "mean"), prec=("precision", "mean"),
        **{f"c{R}": (f"cost_R{R}", "mean") for R in RS}).join(share, on=["arm", "label_delay"])
print(t.loc[[(d, a) for d in (0, 2) for a in ARMS_I]].round(4).to_string())


def g(arm, d, col="gain"):
    return ci[(ci.arm == arm) & (ci.label_delay == d)].sort_values("seed")[col].values


def pt(a, b, d, col="gain"):
    x, y = g(a, d, col), g(b, d, col)
    return f"{(x - y).mean():+.4f} (p={stats.ttest_rel(x, y).pvalue:.4f}, {int((x > y).sum())}/5 seeds)"


for d in (0, 2):
    print(f"\n--- IEEE d={d} paired differences")
    for a, b in [("RECIPE", "-floor"), ("RECIPE", "Periodic-4"), ("RECIPE", "-all"), ("RECIPE", "-keep"), ("RECIPE", "-recal"),
                 ("RECIPE", "Periodic-1"), ("RECIPE", "OURS-N1")]:
        print(f"  gain {a} - {b}: {pt(a, b, d)}")
    print(f"  recall RECIPE - -recal: {pt('RECIPE', '-recal', d, 'recall')}")
    for R in (1000,):
        print(f"  cost R={R} ranking:", ci[ci.label_delay == d].groupby("arm")[f"cost_R{R}"].mean().sort_values().round(0).to_dict())

# ------------------------------------------------------------------ PaySim
sp = pd.read_csv(f"{RES}/h9_paysim_summary.csv"); wp = pd.read_csv(f"{RES}/h9_paysim_windows.csv.gz")
print("\nPaySim rows", len(sp), "dups", sp.duplicated(["arm", "seed", "magnitude"]).sum())
cp = costs(sp, wp, ["seed", "magnitude"])
nd, dr = cp[cp.magnitude == 0], cp[cp.magnitude > 0]
tp_ = pd.DataFrame({
    "FA/no-drift": nd.groupby("arm").n_alarms.mean(), "delay": dr.groupby("arm").delay.mean(), "miss": dr.groupby("arm").missed.mean(),
    "recall_post": dr.groupby("arm").recall_post.mean(), "retr(drift)": dr.groupby("arm").n_retrains.mean(),
    "retr(nodrift)": nd.groupby("arm").n_retrains.mean(), "floor": dr.groupby("arm").n_floor.mean(),
    **{f"c{R}": dr.groupby("arm")[f"cost_R{R}"].mean() for R in RS}}).loc[ARMS_P]
print(tp_.round(3).to_string())
print("\nPaySim miss by magnitude:"); print(dr.groupby(["arm", "magnitude"]).missed.mean().unstack().loc[ARMS_P].round(3).to_string())
print("\nPaySim cost ranking R=1000 (drift runs):", dr.groupby("arm").cost_R1000.mean().sort_values().round(0).to_dict())
print("PaySim cost ranking R=1000 (no drift):", nd.groupby("arm").cost_R1000.mean().sort_values().round(0).to_dict())
a = dr[dr.arm == "RECIPE"].sort_values(["magnitude", "seed"]); b = dr[dr.arm == "-keep"].sort_values(["magnitude", "seed"])
print("RECIPE vs -keep misses:", int(a.missed.sum()), "vs", int(b.missed.sum()), "of", len(a))
a = dr[dr.arm == "RECIPE"].sort_values(["magnitude", "seed"]).recall_post.values
for arm in ("Periodic-7", "-floor", "-all"):
    b = dr[dr.arm == arm].sort_values(["magnitude", "seed"]).recall_post.values
    print(f"recall_post RECIPE - {arm}: {(a - b).mean():+.4f} p={stats.wilcoxon(a, b).pvalue if (a != b).any() else 1:.3f}")
# crossover: R at which RECIPE stops being cheaper than Periodic-1 / schedules, IEEE d=0
for d in (0,):
    for other in ("Periodic-1", "Periodic-4", "OURS-N1"):
        x, y = ci[(ci.arm == "RECIPE") & (ci.label_delay == d)], ci[(ci.arm == other) & (ci.label_delay == d)]
        base = lambda df: 100 * (df.nf - df.tp).mean() + 5 * df.fl.mean()
        dR = y.n_retrains.mean() - x.n_retrains.mean()
        if dR:
            print(f"IEEE d={d}: RECIPE vs {other}: break-even retrain price R* = {(base(x) - base(y)) / dR:.0f} (RECIPE cheaper below if sign of dR>0)")
