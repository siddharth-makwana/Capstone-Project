"""
Shared model/feature state used by both the FastAPI app (main.py) and the
live transaction simulator (simulator.py). Kept in one place so that when
the simulator retrains the model because of detected drift, the SAME model
object is used by /predict and /bank/send-money immediately — no server
restart needed.

Everything model-specific (features, threshold, file name, test metrics) comes from
model_v5_config.json, written by train_model.py.
"""
import os
import json
import threading
import time

import joblib
import pandas as pd
import psycopg2
import psycopg2.pool
import shap
from dotenv import load_dotenv

from features import TRANSACTION_TYPES, build_feature_row  # noqa: F401  (re-exported)

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
MODEL_BASE_PATH = os.getenv("MODEL_BASE_PATH", "./")
MODEL_CONFIG_FILE = os.getenv("MODEL_CONFIG_FILE", "model_v5_config.json")

with open(os.path.join(MODEL_BASE_PATH, MODEL_CONFIG_FILE)) as f:
    CONFIG = json.load(f)

FINAL_FEATURES = CONFIG["features"]
BASE_VERSION = CONFIG["model_version"]
TEST_METRICS = CONFIG["test_metrics"]
MIN_SAMPLES_LEAF = CONFIG["hyperparameters"]["min_samples_leaf"]
OPERATING_THRESHOLD = float(os.getenv("OPERATING_THRESHOLD", CONFIG["operating_threshold"]))

_BASE_MODEL = joblib.load(os.path.join(MODEL_BASE_PATH, CONFIG["model_file"]))
_BASE_EXPLAINER = shap.TreeExplainer(_BASE_MODEL)

# Train-period sample (all train fraud + 100k legit) mixed into every retrain so old
# fraud patterns are not forgotten, and a held-out test-period sample the live simulator
# replays as real traffic. Both written by train_model.py.
REPLAY_DF = pd.read_csv(os.path.join(MODEL_BASE_PATH, "replay_buffer_v5.csv.gz"))
STREAM_DF = pd.read_csv(os.path.join(MODEL_BASE_PATH, "stream_sample_v5.csv.gz"))

_lock = threading.Lock()
_state = {"model": _BASE_MODEL, "version": BASE_VERSION, "explainer": _BASE_EXPLAINER}


def get_model():
    with _lock:
        return _state["model"]


def get_explainer():
    with _lock:
        return _state["explainer"]


def get_version():
    with _lock:
        return _state["version"]


def set_model(new_model, version_label):
    new_explainer = shap.TreeExplainer(new_model)
    with _lock:
        _state["model"] = new_model
        _state["explainer"] = new_explainer
        _state["version"] = version_label


def reset_to_base_model():
    with _lock:
        _state["model"] = _BASE_MODEL
        _state["explainer"] = _BASE_EXPLAINER
        _state["version"] = BASE_VERSION


_KEEPALIVE = {"keepalives": 1, "keepalives_idle": 30, "keepalives_interval": 10, "keepalives_count": 3}


def get_db():
    """A fresh, dedicated connection (used by the simulator's long-lived writer)."""
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL not configured in .env")
    return psycopg2.connect(DATABASE_URL, connect_timeout=10, **_KEEPALIVE)


class _ConnectionPool:
    """Opening a new TLS connection to Supabase costs ~1-2 s, so API requests reuse connections.
    psycopg2's own pools don't fit here: they close every returned connection beyond `minconn`,
    and connect while holding their lock — so the dashboard's parallel requests on each page load
    reconnected one after another (5-7 s). This keeps up to `maxconn` connections open and
    connects outside the lock. A connection idle for more than STALE_AFTER seconds is pinged
    before reuse, because Supabase silently drops idle connections (network blips, laptop sleep)
    and handing out a dead one fails that request with a 500."""

    STALE_AFTER = 30

    def __init__(self, maxconn):
        self._idle = []   # (conn, time it was returned)
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(maxconn)

    def getconn(self):
        if not self._slots.acquire(timeout=30):
            raise psycopg2.pool.PoolError("connection pool exhausted")
        try:
            while True:
                with self._lock:
                    conn, idle_since = self._idle.pop() if self._idle else (None, None)
                if conn is None:
                    return get_db()
                if conn.closed:
                    continue
                if time.time() - idle_since < self.STALE_AFTER or self._alive(conn):
                    return conn
                conn.close()
        except BaseException:
            self._slots.release()
            raise

    @staticmethod
    def _alive(conn):
        try:
            with conn.cursor() as cur:
                cur.execute("select 1")
            conn.rollback()
            return True
        except psycopg2.Error:
            return False

    def putconn(self, conn, close=False):
        try:
            if close or conn.closed:
                conn.close()
            else:
                with self._lock:
                    self._idle.append((conn, time.time()))
        finally:
            self._slots.release()


_pool = None
_pool_lock = threading.Lock()


def get_pool():
    """Shared connection pool for API requests."""
    global _pool
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL not configured in .env")
    with _pool_lock:
        if _pool is None:
            _pool = _ConnectionPool(maxconn=8)
        return _pool


def warm_pool(n=3):
    """Opens n connections in parallel ahead of the first page load (called at server start)."""
    pool = get_pool()
    conns = []

    def _open():
        try:
            conns.append(pool.getconn())
        except Exception as e:
            print(f"[WARN] Could not pre-open a database connection: {e}")

    threads = [threading.Thread(target=_open, daemon=True) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for c in conns:
        pool.putconn(c)
