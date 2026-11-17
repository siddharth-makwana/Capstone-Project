"""Window-level interface over every drift trigger compared in the paper.

Each detector sees one closed window at a time and returns True if drift is signalled
anywhere in that window. Inputs per window (time-ordered):
    err_all   : 0/1 misclassification for every transaction (FP or FN)
    err_fraud : 0/1 miss indicator for fraud transactions only (1 = missed fraud)
    scores    : model fraud probabilities (used by label-free detectors only)
Detectors are re-created after every retrain (standard practice: the reference concept
changes when the model changes).
"""
import math

import numpy as np
from river import drift
from river.drift import binary
from scipy import stats


class Detector:
    name = "base"
    uses_labels = True

    def update_window(self, err_all, err_fraud, scores):
        raise NotImplementedError


# ---------------------------------------------------------------- ours (window-level)
class GatedRecallZTest(Detector):
    """DriftSentry: one-sided two-proportion z-test of current-window recall against the
    pooled recall of the last `ref_windows` windows, gated by a minimum absolute drop."""

    def __init__(self, z=2.33, min_drop=0.10, ref_windows=3, min_ref=2, name="OURS"):
        self.z, self.min_drop, self.ref_windows, self.min_ref = z, min_drop, ref_windows, min_ref
        self.name = name
        self.history = []

    def update_window(self, err_all, err_fraud, scores):
        n = len(err_fraud)
        tp = int(n - err_fraud.sum())
        ref = [h for h in self.history[-self.ref_windows:] if h[1] > 0]
        flag = False
        if n > 0 and len(ref) >= self.min_ref:
            ref_tp, ref_n = sum(h[0] for h in ref), sum(h[1] for h in ref)
            r_ref, r = ref_tp / ref_n, tp / n
            p = (ref_tp + tp) / (ref_n + n)
            se = math.sqrt(p * (1 - p) * (1 / n + 1 / ref_n))
            z = (r_ref - r) / se if se > 0 else 0.0
            flag = (r_ref - r) >= self.min_drop and z >= self.z
        self.history.append((tp, n))
        return flag


# ---------------------------------------------------------------- river, per-instance
class RiverStream(Detector):
    """Wraps a river detector fed one 0/1 error per instance."""

    def __init__(self, factory, name, stream="all"):
        self.factory, self.name, self.stream = factory, name, stream
        self.det = factory()

    def update_window(self, err_all, err_fraud, scores):
        x = err_all if self.stream == "all" else err_fraud
        flag = False
        upd = self.det.update
        for v in x.tolist():
            upd(v)
            if self.det.drift_detected:
                flag = True  # keep consuming so the detector state stays consistent
        return flag


class STEPD(Detector):
    """Nishida & Yamauchi (2007): test of equal proportions between the accuracy of the
    most recent `w` instances and the accuracy of all older instances since reset.
    Applied here to the fraud-class stream (accuracy = recall)."""

    def __init__(self, w=30, alpha=0.003, name="STEPD-fraud", stream="fraud"):
        self.w, self.alpha, self.name, self.stream = w, alpha, name, stream
        self.buf = []
        self.old_n = 0
        self.old_correct = 0

    def _test(self):
        n_r = len(self.buf)
        if self.old_n < self.w or n_r < self.w:
            return False
        r_r = sum(self.buf) / n_r
        r_o = self.old_correct / self.old_n
        if r_r >= r_o:
            return False
        p = (self.old_correct + sum(self.buf)) / (self.old_n + n_r)
        if p in (0.0, 1.0):
            return False
        num = abs(r_o - r_r) - 0.5 * (1 / self.old_n + 1 / n_r)
        z = num / math.sqrt(p * (1 - p) * (1 / self.old_n + 1 / n_r))
        return stats.norm.sf(z) < self.alpha

    def update_window(self, err_all, err_fraud, scores):
        x = err_all if self.stream == "all" else err_fraud
        flag = False
        for e in x.tolist():
            self.buf.append(1 - e)  # correct = 1
            if len(self.buf) > self.w:
                self.old_correct += self.buf.pop(0)
                self.old_n += 1
            if self._test():
                flag = True
        return flag


# ---------------------------------------------------------------- label-free
class ScoreKS(Detector):
    """Label-free: two-sample KS test between the model's score distribution in the current
    window and in the first `ref_windows` windows after (re)start. Bonferroni-free, alpha=0.01.
    Uses a fixed-size subsample so the test isn't trivially significant on huge windows."""
    uses_labels = False

    def __init__(self, alpha=0.01, ref_windows=2, sample=5000, seed=0, name="KS-scores"):
        self.alpha, self.ref_windows, self.sample, self.name = alpha, ref_windows, sample, name
        self.rng = np.random.default_rng(seed)
        self.ref = []

    def _sub(self, s):
        return s if len(s) <= self.sample else self.rng.choice(s, self.sample, replace=False)

    def update_window(self, err_all, err_fraud, scores):
        s = self._sub(scores)
        if len(self.ref) < self.ref_windows:
            self.ref.append(s)
            return False
        ref = np.concatenate(self.ref)
        return stats.ks_2samp(ref, s).pvalue < self.alpha


# ---------------------------------------------------------------- schedules
class Periodic(Detector):
    def __init__(self, every, name=None):
        self.every, self.k = every, 0
        self.name = name or f"Periodic-{every}"

    def update_window(self, err_all, err_fraud, scores):
        self.k += 1
        return self.k % self.every == 0


class Never(Detector):
    name = "Static"

    def update_window(self, err_all, err_fraud, scores):
        return False


def registry(seed=0):
    """name -> zero-arg factory. Kept as factories so each run/retrain gets a fresh one."""
    return {
        "OURS": lambda: GatedRecallZTest(),
        "OURS-z-only": lambda: GatedRecallZTest(min_drop=0.0, name="OURS-z-only"),
        "DROP-only": lambda: GatedRecallZTest(z=-1e9, name="DROP-only"),
        "DDM": lambda: RiverStream(binary.DDM, "DDM"),
        "EDDM": lambda: RiverStream(binary.EDDM, "EDDM"),
        "HDDM_A": lambda: RiverStream(binary.HDDM_A, "HDDM_A"),
        "HDDM_W": lambda: RiverStream(binary.HDDM_W, "HDDM_W"),
        "ADWIN": lambda: RiverStream(drift.ADWIN, "ADWIN"),
        "PageHinkley": lambda: RiverStream(drift.PageHinkley, "PageHinkley"),
        "DDM-fraud": lambda: RiverStream(binary.DDM, "DDM-fraud", stream="fraud"),
        "ADWIN-fraud": lambda: RiverStream(drift.ADWIN, "ADWIN-fraud", stream="fraud"),
        "HDDM_A-fraud": lambda: RiverStream(binary.HDDM_A, "HDDM_A-fraud", stream="fraud"),
        "STEPD-fraud": lambda: STEPD(),
        "KS-scores": lambda: ScoreKS(seed=seed),
        "Periodic-1": lambda: Periodic(1),
        "Periodic-2": lambda: Periodic(2),          # IEEE-CIS (weekly windows)
        "Periodic-3": lambda: Periodic(3),
        "Periodic-4": lambda: Periodic(4),          # IEEE-CIS (weekly windows)
        "Periodic-7": lambda: Periodic(7),
        "Static": lambda: Never(),
    }
