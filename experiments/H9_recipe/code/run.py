"""H9 grid: the full recipe vs one-part-removed arms and the best simple schedules.
IEEE-CIS: 8 arms x 5 seeds x d in {0, 2} (alert budget on where 'recal').
PaySim:   7 arms x 40 H1 scenarios (10 seeds x no drift + 50/100/200), d = 0, frozen threshold (Amendment A1).
Resumable; writes results/h9_{ieee,paysim}_{summary,windows}.*"""
import argparse
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
RES = os.path.join(os.path.dirname(__file__), "..", "results")

# arm -> (detector, train_windows (0 = all), recal)
IEEE_ARMS = {"RECIPE": ("RECIPE-4", 0, True), "-floor": ("OURS", 0, True), "-all": ("RECIPE-4", 1, True),
             "-recal": ("RECIPE-4", 0, False), "-keep": ("HYBRID-4", 0, True), "Periodic-4": ("Periodic-4", 0, True),
             "Periodic-1": ("Periodic-1", 0, True), "OURS-N1": ("OURS", 1, False)}
PAY_ARMS = {"RECIPE": ("RECIPE-7", 0, False), "-floor": ("OURS", 0, False), "-all": ("RECIPE-7", 1, False),
            "-keep": ("HYBRID-7", 0, False), "Periodic-7": ("Periodic-7", 0, False),
            "Periodic-1": ("Periodic-1", 0, False), "OURS-N1": ("OURS", 1, False)}


def ieee_job(a):
    import ieee_runner as R
    arm, seed, d = a
    det, n, rc = IEEE_ARMS[arm]
    s, df = R.run(det, seed, label_delay=d, train_windows=n, recal=rc)
    s.update(arm=arm, train_windows=n, recal=rc)
    df.insert(0, "arm", arm); df.insert(1, "seed", seed); df.insert(2, "label_delay", d)
    return s, df


def paysim_job(a):
    import stream_runner as S
    arm, seed, mag, onset = a
    det, n, rc = PAY_ARMS[arm]
    s, df = S.run(det, seed=seed, magnitude=mag, onset=onset, train_windows=n, recal=rc)
    s.update(arm=arm, train_windows=n, recal=rc)
    df.insert(0, "arm", arm); df.insert(1, "seed", seed); df.insert(2, "magnitude", mag)
    return s, df


def grid(name, jobs, key_cols, job_key, init, initargs, fn, procs):
    sp, wp = os.path.join(RES, f"h9_{name}_summary.csv"), os.path.join(RES, f"h9_{name}_windows.csv.gz")
    if os.path.exists(sp):
        prev = pd.read_csv(sp)
        done = {tuple(int(v) if isinstance(v, (int, float, np.integer)) and not isinstance(v, bool) else v
                      for v in row) for row in prev[key_cols].values.tolist()}
        jobs = [j for j in jobs if job_key(j) not in done]
    print(f"{name}: {len(jobs)} runs", flush=True)
    jobs.sort(key=lambda j: (j[0] != "Periodic-1", j[0] not in ("RECIPE", "-keep", "-floor", "-recal", "Periodic-4", "Periodic-7")))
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
    ieee = [(arm, s, d) for d in (0, 2) for s in range(5) for arm in IEEE_ARMS]
    grid("ieee", ieee, ["arm", "seed", "label_delay"], lambda j: (j[0], j[1], j[2]), R.init_worker, (2,), ieee_job, a.procs)
    pay = []
    for mag in (0, 50, 100, 200):
        for seed in range(10):
            onset = int(np.random.default_rng(40_000 + seed).integers(18, 25)) if mag else None   # as H1
            for arm in PAY_ARMS:
                pay.append((arm, seed, mag, onset))
    grid("paysim", pay, ["arm", "seed", "magnitude"], lambda j: (j[0], j[1], j[2]), S.init_worker, (2,), paysim_job, a.procs)
