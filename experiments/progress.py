"""Live progress bar for a grid. Usage: python experiments/progress.py [h1b|h8] [--once]"""
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GRIDS = {   # name -> (summary csv, grouping column, {group: runs}, label suffix, process pattern)
    "h1b": ("H1b_small_windows/results/h1b_summary.csv", "window_hours", {6: 180, 2: 180}, " h",
            "H1b_small_windows/code/run.py"),
    "h8": ("H8_three_day_retraining/results/h8_summary.csv", "label_delay", {0: 45, 2: 45, 5: 45}, " d=",
           "H8_three_day_retraining/code/run.py"),
}
NAME = next((a for a in sys.argv[1:] if a in GRIDS), "h1b")
_rel, COL, TOTAL, SUF, PROC = GRIDS[NAME]
SUMMARY = os.path.join(ROOT, "experiments", _rel)
WIDTH = 40


def counts():
    done = {k: 0 for k in TOTAL}
    if os.path.exists(SUMMARY):
        with open(SUMMARY) as f:
            head = f.readline().strip().split(",")
            col = head.index(COL)
            for line in f:
                v = line.rstrip("\n").split(",")
                if len(v) > col and v[col]:
                    done[int(float(v[col]))] = done.get(int(float(v[col])), 0) + 1
    return done


def bar(n, total):
    k = int(WIDTH * n / total) if total else 0
    return "█" * k + "░" * (WIDTH - k)


def running():
    return subprocess.run(["pgrep", "-f", PROC], capture_output=True).returncode == 0


def power():
    out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout
    src = "AC" if "AC Power" in out else "BATTERY"
    pct = next((w for w in out.split() if w.endswith("%;")), "?").rstrip(";")
    return f"{src} {pct}"


def main(once=False):
    t0, n0 = time.time(), sum(counts().values())
    while True:
        d = counts()
        n, total = sum(d.values()), sum(TOTAL.values())
        rate = (n - n0) / (time.time() - t0) if n > n0 else 0
        eta = f"{(total - n) / rate / 3600:.1f} h" if rate else "estimating…"
        lines = [
            f"{NAME.upper()}   {time.strftime('%H:%M:%S')}   power: {power()}   "
            f"{'RUNNING' if running() else 'NOT RUNNING'}",
            "",
            f"  total  {bar(n, total)}  {n:3d}/{total}  ({100 * n / total:4.1f}%)   left: {total - n}   ETA: {eta}",
        ] + [f"  {(SUF.strip() + str(k)) if SUF.startswith(' d') else (str(k) + SUF):>5}  {bar(d[k], TOTAL[k])}  {d[k]:3d}/{TOTAL[k]}"
             for k in TOTAL]
        if once:
            print("\n".join(lines))
            return
        sys.stdout.write("\033[2J\033[H" + "\n".join(lines) + "\n\n  (ETA uses the rate since this window opened; Ctrl+C to close)\n")
        sys.stdout.flush()
        if n >= total:
            print(f"\n  {NAME.upper()} COMPLETE")
            return
        time.sleep(20)


if __name__ == "__main__":
    main(once="--once" in sys.argv)
