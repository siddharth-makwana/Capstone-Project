"""H1b grid: window length {6 h, 2 h} x 6 triggers x {no drift, 100/day, 200/day} x 10 seeds.
24 h reference values come from H1. Resumable; appends to results/h1b_summary.csv."""
import argparse
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import stream_runner as S  # noqa: E402

RES = os.path.join(os.path.dirname(__file__), "..", "results")
TRIGGERS = ["OURS", "DROP-only", "OURS-z-only", "HDDM_A-fraud", "DDM-fraud", "Static"]


def job(a):
    det, seed, m_day, onset_day, wh = a
    mag = int(round(m_day * wh / 24)) if m_day else 0
    onset = onset_day * 24 // wh if m_day else None          # first window of the onset day
    s, df = S.run(det, seed=seed, magnitude=mag, onset=onset)
    s.update({"window_hours": wh, "m_day": m_day, "onset_day": onset_day if m_day else None,
              "delay_hours": s["delay"] * wh if m_day else np.nan})
    df.insert(0, "detector", det)
    df.insert(1, "seed", seed)
    df.insert(2, "m_day", m_day)
    df.insert(3, "window_hours", wh)
    return s, df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window-hours", type=int, nargs="+", default=[6, 2])
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--procs", type=int, default=5)
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    sp, wp = os.path.join(RES, "h1b_summary.csv"), os.path.join(RES, "h1b_windows.csv.gz")
    for wh in a.window_hours:
        done = set()
        if os.path.exists(sp):
            p = pd.read_csv(sp)
            done = set(zip(p.detector, p.seed, p.m_day, p.window_hours))
        jobs = []
        for m_day in (0, 100, 200):
            for seed in range(a.seeds):
                onset_day = int(np.random.default_rng(40_000 + seed).integers(18, 25))   # same as H1
                for det in TRIGGERS:
                    if (det, seed, m_day, wh) not in done:
                        jobs.append((det, seed, m_day, onset_day, wh))
        print(f"window {wh} h: {len(jobs)} runs", flush=True)
        with Pool(a.procs, initializer=S.init_worker, initargs=(2, wh)) as pool:
            for i, (s, df) in enumerate(pool.imap_unordered(job, jobs), 1):
                pd.DataFrame([s]).to_csv(sp, mode="a", header=not os.path.exists(sp), index=False)
                df.to_csv(wp, mode="a", header=not os.path.exists(wp), index=False, compression="gzip")
                if i % 30 == 0 or i == len(jobs):
                    print(f"  {wh} h: {i}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
