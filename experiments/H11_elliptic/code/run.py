"""H11 grid: Elliptic Bitcoin stream, 3 model families x 7 arms x 5 seeds x d in {0,1} = 210 runs.
Resumable; writes results/h11_summary.csv and h11_windows.csv.gz. --smoke: seed 0, d=0, Static+RECIPE only."""
import argparse
import os
import sys
from multiprocessing import Pool

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
RES = os.path.join(os.path.dirname(__file__), "..", "results")

# arm -> (detector, train_windows (0 = all), recal)
ARMS = {"Static": ("Static", 1, False), "OURS-N1": ("OURS", 1, False), "RECIPE": ("RECIPE-2", 0, True),
        "RECIPE-N1": ("RECIPE-2", 1, True), "Periodic-2": ("Periodic-2", 0, True),
        "Periodic-1": ("Periodic-1", 0, True), "ADWIN": ("ADWIN", 1, False)}


def job(a):
    import elliptic_runner as R
    family, arm, seed, d = a
    det, n, rc = ARMS[arm]
    s, df = R.run(det, seed, label_delay=d, train_windows=n, recal=rc)
    s.update(family=family, arm=arm, train_windows=n, recal=rc)
    df.insert(0, "family", family); df.insert(1, "arm", arm); df.insert(2, "seed", seed); df.insert(3, "label_delay", d)
    return s, df


def init(family):
    import elliptic_runner as R
    R.init_worker(2, 7, family)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=5)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--families", nargs="+", default=["rf", "lgbm", "xgb"])
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    name = "h11_smoke" if a.smoke else "h11"
    sp, wp = os.path.join(RES, f"{name}_summary.csv"), os.path.join(RES, f"{name}_windows.csv.gz")
    done = set()
    if os.path.exists(sp):
        done = {(r.family, r.arm, int(r.seed), int(r.label_delay)) for r in pd.read_csv(sp).itertuples()}
    for fam in a.families:
        jobs = ([(fam, arm, 0, 0) for arm in ("Static", "RECIPE")] if a.smoke
                else [(fam, arm, s, d) for d in (0, 1) for s in range(5) for arm in ARMS])
        jobs = [j for j in jobs if j not in done]
        print(f"{fam}: {len(jobs)} runs", flush=True)
        if not jobs:
            continue
        jobs.sort(key=lambda j: j[1] != "Periodic-1")
        with Pool(a.procs, initializer=init, initargs=(fam,)) as pool:
            for i, (s, df) in enumerate(pool.imap_unordered(job, jobs), 1):
                pd.DataFrame([s]).to_csv(sp, mode="a", header=not os.path.exists(sp), index=False)
                df.to_csv(wp, mode="a", header=not os.path.exists(wp), index=False, compression="gzip")
                if i % 10 == 0 or i == len(jobs):
                    print(f"  {fam}: {i}/{len(jobs)}", flush=True)
