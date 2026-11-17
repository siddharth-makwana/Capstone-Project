"""H1 grid: every trigger x (no-drift + 3 magnitudes) x 10 seeds. Parallel over runs.

Usage (from project root):
    .venv-research/bin/python experiments/H1_detector_comparison/code/run.py [--label-delay D] [--out NAME]
Appends one summary row per run to results/<out>_summary.csv and per-window rows to
results/<out>_windows.csv.gz, so an interrupted grid can be resumed.
"""
import argparse
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import stream_runner as S  # noqa: E402
from detectors import registry  # noqa: E402

RES = os.path.join(os.path.dirname(__file__), "..", "results")
H1_TRIGGERS = ["OURS", "OURS-z-only", "DROP-only", "DDM", "EDDM", "HDDM_A", "HDDM_W", "ADWIN", "PageHinkley",
               "DDM-fraud", "ADWIN-fraud", "HDDM_A-fraud", "STEPD-fraud", "KS-scores",
               "Periodic-1", "Periodic-3", "Periodic-7", "Static"]
assert all(t in registry() for t in H1_TRIGGERS)


def job(args):
    det, seed, mag, onset, delay = args
    s, df = S.run(det, seed=seed, magnitude=mag, onset=onset, label_delay=delay)
    df.insert(0, "detector", det)
    df.insert(1, "seed", seed)
    df.insert(2, "magnitude", mag)
    df.insert(3, "label_delay", delay)
    return s, df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label-delay", type=int, nargs="+", default=[0])
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--magnitudes", type=int, nargs="+", default=[0, 50, 100, 200])
    # the 18 triggers pre-registered in protocol.md (not registry(), which also holds IEEE-CIS schedules)
    ap.add_argument("--detectors", nargs="+", default=H1_TRIGGERS)
    ap.add_argument("--out", default="h1")
    ap.add_argument("--procs", type=int, default=5)
    a = ap.parse_args()

    os.makedirs(RES, exist_ok=True)
    summ_path = os.path.join(RES, f"{a.out}_summary.csv")
    win_path = os.path.join(RES, f"{a.out}_windows.csv.gz")
    done = set()
    if os.path.exists(summ_path):
        prev = pd.read_csv(summ_path)
        done = set(zip(prev.detector, prev.seed, prev.magnitude, prev.label_delay))

    jobs = []
    for delay in a.label_delay:
        for mag in a.magnitudes:
            for seed in range(a.seeds):
                onset = int(np.random.default_rng(40_000 + seed).integers(18, 25)) if mag else None
                for det in a.detectors:
                    if (det, seed, mag, delay) not in done:
                        jobs.append((det, seed, mag, onset, delay))
    # expensive jobs first for better packing
    jobs.sort(key=lambda j: (j[0] != "Periodic-1", j[0] not in ("KS-scores", "Periodic-3")))
    print(f"{len(jobs)} runs to do ({len(done)} already done)", flush=True)

    with Pool(a.procs, initializer=S.init_worker, initargs=(2,)) as pool:
        for i, (s, df) in enumerate(pool.imap_unordered(job, jobs), 1):
            pd.DataFrame([s]).to_csv(summ_path, mode="a", header=not os.path.exists(summ_path), index=False)
            df.to_csv(win_path, mode="a", header=not os.path.exists(win_path), index=False, compression="gzip")
            if i % 20 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
