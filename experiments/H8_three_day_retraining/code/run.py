"""H8 grid: IEEE-CIS with 3-day windows. Periodic-1 (3 d), Periodic-2 (6 d), Periodic-4 (12 d), OURS
x N in {1, all} + Static, x 5 seeds x d in {0, 2, 5} windows. Resumable; writes results/h8_{summary,windows}.*"""
import argparse
import os
import sys
from multiprocessing import Pool

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
RES = os.path.join(os.path.dirname(__file__), "..", "results")
WINDOW_DAYS = 3
TRIGGERS = ["Periodic-1", "Periodic-2", "Periodic-4", "OURS"]


def job(a):
    import ieee_runner as R
    det, seed, d, n = a
    s, df = R.run(det, seed, label_delay=d, train_windows=n)
    s.update(train_windows=n, window_days=WINDOW_DAYS)
    df.insert(0, "detector", det); df.insert(1, "seed", seed); df.insert(2, "label_delay", d); df.insert(3, "train_windows", n)
    return s, df


def jobs():
    out = [(t, s, d, n) for d in (0, 2, 5) for s in range(5) for t in TRIGGERS for n in (1, 0)]
    out += [("Static", s, d, 1) for d in (0, 2, 5) for s in range(5)]
    return out


if __name__ == "__main__":
    import ieee_runner as R
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=5)
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    sp, wp = os.path.join(RES, "h8_summary.csv"), os.path.join(RES, "h8_windows.csv.gz")
    todo = jobs()
    if os.path.exists(sp):
        p = pd.read_csv(sp)
        done = set(zip(p.detector, p.seed.astype(int), p.label_delay.astype(int), p.train_windows.astype(int)))
        todo = [j for j in todo if j not in done]
    todo.sort(key=lambda j: (j[0] != "Periodic-1", j[3] != 0, j[0] != "Periodic-2"))   # heaviest first
    print(f"H8: {len(todo)} runs", flush=True)
    with Pool(a.procs, initializer=R.init_worker, initargs=(2, WINDOW_DAYS)) as pool:
        for i, (s, df) in enumerate(pool.imap_unordered(job, todo), 1):
            pd.DataFrame([s]).to_csv(sp, mode="a", header=not os.path.exists(sp), index=False)
            df.to_csv(wp, mode="a", header=not os.path.exists(wp), index=False, compression="gzip")
            if i % 10 == 0 or i == len(todo):
                print(f"  H8: {i}/{len(todo)}", flush=True)
