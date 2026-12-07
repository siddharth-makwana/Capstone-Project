"""H10 analysis: locked pass criteria, predictions, paired tests, cost grid (LightGBM, XGBoost vs RF from H9)."""
import os
import pandas as pd
from scipy import stats

HERE = os.path.dirname(__file__)
RES = os.path.join(HERE, "results")
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
RS = [0, 100, 1000, 10000]
ARMS = ["Static", "OURS-N1", "RECIPE", "RECIPE-N1", "Periodic-4", "Periodic-1", "ADWIN"]

s = pd.read_csv(f"{RES}/h10_ieee_summary.csv"); w = pd.read_csv(f"{RES}/h10_ieee_windows.csv.gz")
print("rows", len(s), "dups", s.duplicated(["family", "arm", "seed", "label_delay"]).sum())
s["gain"] = s.auc_pr - s.static_auc_pr
g = w.groupby(["family", "arm", "seed", "label_delay"]).agg(nf=("n_fraud", "sum"), tp=("tp", "sum"), fl=("flagged", "sum"), n=("n", "sum")).reset_index()
c = s.merge(g, on=["family", "arm", "seed", "label_delay"])
c["share"] = c.fl / c.n
for R in RS:
    c[f"cost_R{R}"] = 100 * (c.nf - c.tp) + 5 * c.fl + R * c.n_retrains

# RF reference from H9 (same arms under H9 names)
h9 = pd.read_csv(os.path.join(HERE, "..", "H9_recipe", "results", "h9_ieee_summary.csv"))
h9["gain"] = h9.auc_pr - h9.static_auc_pr
print("\nRF (H9) mean gain d=0:", h9[h9.label_delay == 0].groupby("arm").gain.mean().round(4).to_dict())
print("RF (H9) static AUC-PR d=0:", round(h9[h9.label_delay == 0].static_auc_pr.mean(), 4))

for fam in ("lgbm", "xgb"):
    f = c[c.family == fam]
    print(f"\n================ {fam.upper()} ================")
    print("Static-arm AUC-PR by delay:", f[f.arm == "Static"].groupby("label_delay").auc_pr.mean().round(4).to_dict())
    t = f.groupby(["label_delay", "arm"]).agg(gain=("gain", "mean"), sd=("gain", "std"), retr=("n_retrains", "mean"),
        alarms=("n_alarms", "mean"), floor=("n_floor", "mean"), recall=("recall", "mean"), prec=("precision", "mean"),
        share=("share", "mean"), **{f"c{R}": (f"cost_R{R}", "mean") for R in RS})
    print(t.loc[[(d, a) for d in (0, 2) for a in ARMS]].round(4).to_string())

    def G(arm, d):
        return f[(f.arm == arm) & (f.label_delay == d)].sort_values("seed").gain.values

    def pt(a, b, d):
        x, y = G(a, d), G(b, d)
        diff = (x - y).mean()
        p = stats.ttest_rel(x, y).pvalue if (x != y).any() else 1.0
        return diff, p, int((x > y).sum())

    for d in (0, 2):
        print(f"\n--- {fam} d={d} paired differences in gain")
        for a, b in [("OURS-N1", "Static"), ("Periodic-4", "OURS-N1"), ("Periodic-1", "Periodic-4"), ("RECIPE", "Periodic-4"),
                     ("RECIPE", "OURS-N1"), ("RECIPE", "RECIPE-N1"), ("ADWIN", "OURS-N1"), ("RECIPE", "Periodic-1")]:
            df_, p, k = pt(a, b, d)
            print(f"  {a} - {b}: {df_:+.4f} (p={p:.4f}, {k}/5)")
        print(f"  cost R=1000 ranking:", f[f.label_delay == d].groupby("arm").cost_R1000.mean().sort_values().round(0).to_dict())
    # ---- locked criteria (d=0)
    d = 0
    p1 = [pt("OURS-N1", "Static", d), pt("Periodic-4", "OURS-N1", d), pt("Periodic-1", "Periodic-4", d)]
    c1 = all(m > 0 and p < 0.05 for m, p, _ in p1)
    m2 = pt("RECIPE", "Periodic-4", d)[0]; c2 = abs(m2) <= 0.005
    m3a, m3b = pt("RECIPE", "OURS-N1", d)[0], pt("RECIPE", "RECIPE-N1", d)[0]; c3 = m3a >= 0.015 and m3b >= 0.005
    al = f[(f.arm == "RECIPE") & (f.label_delay == d)].n_alarms.mean(); c4 = al <= 1.0
    print(f"\nCRITERIA {fam} (d=0): 1 ordering={'PASS' if c1 else 'FAIL'} ({[round(m,4) for m,_,_ in p1]}, p={[round(p,4) for _,p,_ in p1]}); "
          f"2 |RECIPE-P4|={abs(m2):.4f} {'PASS' if c2 else 'FAIL'}; 3 R-OURS={m3a:+.4f}, R-N1={m3b:+.4f} {'PASS' if c3 else 'FAIL'}; "
          f"4 alarms={al:.2f} {'PASS' if c4 else 'FAIL'}")
    # predictions 3, 6
    print("Pred3 Periodic-1 gain d=0:", round(G('Periodic-1', 0).mean(), 4), "(RF 0.0676)")
    print("Pred6 gains lower at d=2 for all arms:", {a: bool(G(a, 2).mean() < G(a, 0).mean()) for a in ARMS if a != "Static"})
