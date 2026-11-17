"""H5 grid on IEEE-CIS. Resumable; appends to results/h5_summary.csv and h5_weeks.csv.gz."""
import argparse
import os
import sys
from multiprocessing import Pool

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import ieee_runner as R  # noqa: E402

RES = os.path.join(os.path.dirname(__file__), "..", "results")
TRIGGERS = ["Static", "Periodic-1", "Periodic-2", "Periodic-4", "OURS", "OURS-z-only", "DROP-only",
            "DDM", "ADWIN", "DDM-fraud", "ADWIN-fraud", "STEPD-fraud", "KS-scores"]


def job(a):
    det, seed, d = a
    s, df = R.run(det, seed, label_delay=d)
    df.insert(0, "detector", det)
    df.insert(1, "seed", seed)
    df.insert(2, "label_delay", d)
    return s, df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--delays", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--procs", type=int, default=5)
    ap.add_argument("--triggers", nargs="+", default=TRIGGERS)   # H6 passes its own variants
    ap.add_argument("--out", default="h5")
    ap.add_argument("--res-dir", default=RES)
    a = ap.parse_args()
    os.makedirs(a.res_dir, exist_ok=True)
    sp, wp = os.path.join(a.res_dir, f"{a.out}_summary.csv"), os.path.join(a.res_dir, f"{a.out}_weeks.csv.gz")
    done = set()
    if os.path.exists(sp):
        p = pd.read_csv(sp)
        done = set(zip(p.detector, p.seed, p.label_delay))
    jobs = [(t, s, d) for d in a.delays for s in range(a.seeds) for t in a.triggers if (t, s, d) not in done]
    jobs.sort(key=lambda j: not j[0].startswith("Periodic"))
    print(f"{len(jobs)} runs", flush=True)
    with Pool(a.procs, initializer=R.init_worker, initargs=(2,)) as pool:
        for i, (s, df) in enumerate(pool.imap_unordered(job, jobs), 1):
            pd.DataFrame([s]).to_csv(sp, mode="a", header=not os.path.exists(sp), index=False)
            df.to_csv(wp, mode="a", header=not os.path.exists(wp), index=False, compression="gzip")
            if i % 10 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)}", flush=True)
