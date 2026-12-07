"""H11 fitness gate, exactly as registered: RF Static arm, mean per-window AUC-PR in steps 36-42 must be >= 0.05
below steps 16-25 (mean over 5 seeds). week = step - 1, so steps 16-25 = weeks 15-24, steps 36-42 = weeks 35-41."""
import os, sys, warnings
import numpy as np
warnings.filterwarnings("ignore")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import elliptic_runner as R
R.init_worker(4, 7, "rf")
res = []
for seed in range(5):
    _, df = R.run("Static", seed, label_delay=0)
    a = df[(df.week >= 15) & (df.week <= 24)].static_auc_pr.mean()
    b = df[(df.week >= 35) & (df.week <= 41)].static_auc_pr.mean()
    res.append((a, b)); print(f"seed {seed}: steps16-25 {a:.4f}  steps36-42 {b:.4f}  drop {a-b:+.4f}", flush=True)
a, b = np.mean([r[0] for r in res]), np.mean([r[1] for r in res])
print(f"MEAN: early {a:.4f} late {b:.4f} drop {a-b:+.4f} -> gate {'PASS' if a-b >= 0.05 else 'FAIL'} (needs >= 0.05)")
