"""H7 grid: retrain on the last N labelled windows (N = 2, 4, all; N = 1 comes from H5/H1).
IEEE-CIS: OURS, Periodic-4, Periodic-1 x 5 seeds x d in {0, 2}.
PaySim:   OURS, Periodic-7, Periodic-1 x H1 scenarios (10 seeds x no drift + 50/100/200), d = 0.
Resumable; writes results/h7_{ieee,paysim}_{summary,windows}.*"""
import argparse
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
RES = os.path.join(os.path.dirname(__file__), "..", "results")
NS = [2, 4, 0]                     # 0 = all labelled windows so far


def ieee_job(a):
    import ieee_runner as R
    det, seed, d, n = a
    s, df = R.run(det, seed, label_delay=d, train_windows=n)
    s["train_windows"] = n
    df.insert(0, "detector", det); df.insert(1, "seed", seed); df.insert(2, "label_delay", d); df.insert(3, "train_windows", n)
    return s, df


def paysim_job(a):
    import stream_runner as S
    det, seed, mag, onset, n = a
    s, df = S.run(det, seed=seed, magnitude=mag, onset=onset, train_windows=n)
    s["train_windows"] = n
    df.insert(0, "detector", det); df.insert(1, "seed", seed); df.insert(2, "magnitude", mag); df.insert(3, "train_windows", n)
    return s, df


def grid(name, jobs, key_cols, job_key, init, initargs, fn, procs):
    """key_cols: summary columns identifying a run; job_key(job) -> the same values for a job tuple."""
    sp, wp = os.path.join(RES, f"h7_{name}_summary.csv"), os.path.join(RES, f"h7_{name}_windows.csv.gz")
    if os.path.exists(sp):
        prev = pd.read_csv(sp)
        done = {tuple(int(v) if isinstance(v, (int, np.integer, float)) and not isinstance(v, bool) else v
                      for v in row) for row in prev[key_cols].values.tolist()}
        jobs = [j for j in jobs if job_key(j) not in done]
    print(f"{name}: {len(jobs)} runs", flush=True)
    jobs.sort(key=lambda j: (j[0] != "Periodic-1", j[-1] != 0))      # heaviest first
    with Pool(procs, initializer=init, initargs=initargs) as pool:
        for i, (s, df) in enumerate(pool.imap_unordered(fn, jobs), 1):
            pd.DataFrame([s]).to_csv(sp, mode="a", header=not os.path.exists(sp), index=False)
            df.to_csv(wp, mode="a", header=not os.path.exists(wp), index=False, compression="gzip")
            if i % 20 == 0 or i == len(jobs):
                print(f"  {name}: {i}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=5)
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    import ieee_runner as R
    import stream_runner as S
    ieee = [(t, s, d, n) for d in (0, 2) for s in range(5) for t in ("OURS", "Periodic-4", "Periodic-1") for n in NS]
    grid("ieee", ieee, ["detector", "seed", "label_delay", "train_windows"], lambda j: (j[0], j[1], j[2], j[3]),
         R.init_worker, (2,), ieee_job, a.procs)
    pay = []
    for mag in (0, 50, 100, 200):
        for seed in range(10):
            onset = int(np.random.default_rng(40_000 + seed).integers(18, 25)) if mag else None   # as H1
            for t in ("OURS", "Periodic-7", "Periodic-1"):
                for n in NS:
                    pay.append((t, seed, mag, onset, n))
    grid("paysim", pay, ["detector", "seed", "magnitude", "train_windows"], lambda j: (j[0], j[1], j[2], j[4]),
         S.init_worker, (2,), paysim_job, a.procs)
