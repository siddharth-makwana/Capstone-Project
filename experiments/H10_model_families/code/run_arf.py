"""H10 ARF arms (River AdaptiveRandomForest, 10 trees). --time: ARF-online, seed 0, d=0 only, prints elapsed time.
Details fixed in protocol Amendment A1."""
import argparse, copy, os, sys, time, warnings
import joblib, numpy as np, pandas as pd
from river import forest
from sklearn.metrics import average_precision_score
warnings.filterwarnings("ignore")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
RES = os.path.join(os.path.dirname(__file__), "..", "results")
import ieee_data as ID  # noqa: E402

N_FEATS, ARF_TREES, REPLAY_LEGIT, RETRAIN_LEGIT, OVERSAMPLE = 50, 10, 30_000, 20_000, 5


def rows(X, names):
    return [dict(zip(names, r)) for r in X]


def pp(model, xs):
    out = np.empty(len(xs))
    for i, x in enumerate(xs):
        out[i] = model.predict_proba_one(x).get(1, 0.0)
    return out


def learn(model, xs, y, rng):
    for i in rng.permutation(len(xs)):
        model.learn_one(xs[i], int(y[i]))


def setup(seed):
    df = ID.stream()
    rf, _ = joblib.load(os.path.join(ID.CACHE, "ieee_base.joblib"))
    feats = ID.features(df)
    names = [feats[i] for i in np.argsort(-rf.feature_importances_)[:N_FEATS]]
    tr = df[df.week < ID.TRAIN_WEEKS]
    rep = pd.concat([tr[tr.isFraud == 1], tr[tr.isFraud == 0].sample(n=REPLAY_LEGIT, random_state=42)])
    rng = np.random.default_rng(seed)
    fit, val = rep[rep.week < ID.TRAIN_WEEKS - 1], tr[tr.week == ID.TRAIN_WEEKS - 1]
    m = forest.ARFClassifier(n_models=ARF_TREES, seed=seed)
    learn(m, rows(fit[names].values, names), fit.isFraud.values, rng)
    vs = np.sort(pp(m, rows(val[names].values, names))[val.isFraud.values == 1])
    thr = float(vs[int(len(vs) * (1 - ID.TARGET_RECALL))])
    m = forest.ARFClassifier(n_models=ARF_TREES, seed=seed)
    learn(m, rows(rep[names].values, names), rep.isFraud.values, rng)
    stream = df[df.week >= ID.TRAIN_WEEKS]
    return m, thr, names, stream


def run(seed, d, online):
    t0 = time.time()
    model, thr, names, st = setup(seed)
    weeks = sorted(st.week.unique()); idx = {w: np.flatnonzero(st.week.values == w) for w in weeks}
    boot = np.random.default_rng(30_000 + seed); rng = np.random.default_rng(seed + 1)
    hist, out, q0 = {}, [], None
    for w in weeks:
        i = boot.choice(idx[w], size=len(idx[w]), replace=True)
        win = st.iloc[i]; y = win.isFraud.values
        p = pp(model, rows(win[names].values, names))
        if q0 is None:
            q0 = float((p >= thr).mean())
        pred = (p >= (float(np.quantile(p, 1 - q0)) if (online and w != weeks[0]) else thr))
        hist[w] = win
        tp = int((pred & (y == 1)).sum())
        out.append({"week": w, "n": len(y), "n_fraud": int(y.sum()), "tp": tp, "flagged": int(pred.sum()),
                    "recall": tp / max(y.sum(), 1), "precision": tp / max(pred.sum(), 1), "auc_pr": average_precision_score(y, p)})
        if online and (w - d) in hist:
            lw = hist.pop(w - d); fr, lg = lw[lw.isFraud == 1], lw[lw.isFraud == 0]
            lg = lg.sample(n=min(RETRAIN_LEGIT, len(lg)), random_state=seed)
            tr = pd.concat([lg] + [fr] * (1 + OVERSAMPLE))
            learn(model, rows(tr[names].values, names), tr.isFraud.values, rng)
    df = pd.DataFrame(out)
    return {"arm": "ARF-online" if online else "ARF-static", "seed": seed, "label_delay": d, "auc_pr": df.auc_pr.mean(),
            "recall": df.recall.mean(), "precision": df.precision.mean(), "sec": time.time() - t0}, df


def job(a):
    seed, d, online = a
    s, df = run(seed, d, online)
    df.insert(0, "arm", s["arm"]); df.insert(1, "seed", seed); df.insert(2, "label_delay", d)
    return s, df


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--time", action="store_true")
    ap.add_argument("--full", action="store_true"); ap.add_argument("--procs", type=int, default=5); a = ap.parse_args()
    if a.full:
        from multiprocessing import Pool
        sp, wp = os.path.join(RES, "h10_arf_summary.csv"), os.path.join(RES, "h10_arf_windows.csv.gz")
        done = set()
        if os.path.exists(sp):
            done = {(r.arm, int(r.seed), int(r.label_delay)) for r in pd.read_csv(sp).itertuples()}
        jobs = [(s, d, on) for on in (True, False) for d in (0, 2) for s in range(5)]
        jobs = [j for j in jobs if ("ARF-online" if j[2] else "ARF-static", j[0], j[1]) not in done]
        print(len(jobs), "ARF runs", flush=True)
        with Pool(a.procs) as pool:
            for i, (s, df) in enumerate(pool.imap_unordered(job, jobs), 1):
                pd.DataFrame([s]).to_csv(sp, mode="a", header=not os.path.exists(sp), index=False)
                df.to_csv(wp, mode="a", header=not os.path.exists(wp), index=False, compression="gzip")
                print(f"  ARF {i}/{len(jobs)}", flush=True)
        sys.exit(0)
    s, df = run(0, 0, True)
    print(s)
    df.to_csv(os.path.join(RES, "arf_timing_windows.csv"), index=False)
    pd.DataFrame([s]).to_csv(os.path.join(RES, "arf_timing_summary.csv"), index=False)
