# DriftSentry Dashboard

Full-stack live dashboard for the DriftSentry fraud detection system — React frontend, FastAPI backend, Supabase (Postgres) database.

DriftSentry is a closed loop: it **monitors** recall on every window of transactions, **detects** when
a new fraud pattern makes recall drop significantly, **retrains** itself on the new pattern plus a replay
of its original training data, and **hot-swaps** the new model in — with no manual step.

## Folder structure

```
dashboard/
  database/schema*.sql            # run once in Supabase SQL Editor
  backend/
    features.py                   # feature engineering — shared by training AND serving
    drift.py                      # drift test (z-test on recall) + retrain — shared offline/live
    scam_patterns.py              # the injected "new scam" patterns
    train_model.py                # Phase 5: trains the v5 base model
    offline_drift_experiment.py   # Phases 6-8 on the real held-out data -> CSVs + plots
    model_state.py / main.py      # FastAPI app serving the model
    simulator.py                  # live closed loop behind the "Live Drift Simulator" tab
    seed_data.py                  # uploads the offline results into Supabase
    seed_bank_accounts.py         # demo accounts for the SecureBank tab
  frontend/                       # React (Vite) dashboard UI
```

## 1. Database setup (one time)

In Supabase → SQL Editor, run `database/schema.sql`, then `schema_bank_addon.sql`, then `schema_live_simulator.sql`.

## 2. Backend setup

```bash
cd dashboard/backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# then edit .env and fill in:
#   DATABASE_URL=postgresql://postgres:<your-password>@db.dchwrzpeykqxerpukncv.supabase.co:5432/postgres
#   MODEL_BASE_PATH=/Users/siddharthmakwana/Desktop/ML capstone project/

python train_model.py                 # ~1 min: model_v5_honest.pkl + model_v5_config.json + replay/stream samples
python offline_drift_experiment.py    # ~30 s: drift_detection_results.csv, retrain_log.csv, plots
python seed_data.py                   # uploads those results into Supabase
python seed_bank_accounts.py          # (re)creates the SecureBank demo accounts
uvicorn main:app --reload --port 8000
```

Check it's alive: open `http://localhost:8000/health` and `http://localhost:8000/docs`.

## 3. Frontend setup

Open a **second terminal** (keep the backend running in the first):

```bash
cd dashboard/frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Results (v5, reproducible with the scripts above)

**Base model** — random forest on leakage-free features, tested once on the chronologically held-out last 20% of PaySim
(1,272,524 transactions, 4,254 fraud):

| Metric | Value |
|---|---|
| AUC-PR | 0.462 (Transfers 0.576, Cash-outs 0.521) |
| Recall / Precision @ 0.7 | 0.815 / 0.172 |
| Recall / Precision @ 0.9 | 0.768 / 0.203 |

Earlier versions reported higher numbers (v3: AUC-PR 0.714) because they used recipient-balance columns.
In PaySim, 99.3% of fraudulent TRANSFERs have a recipient balance of 0 → 0 and 0.0% of genuine ones do — a
simulator artifact that acts as a hidden label. v5 removes all balance columns and adds `hour_of_day`
(fraud is ~23× more common at night), a signal any real bank has at transaction time.

**Offline closed loop** (`offline_drift_experiment.py`, one window per day of the held-out period):

- Real stream only: **0 drift alerts in 17 days** (no false alarms).
- Small-value transfer ring injected from day 20: detected the same day, retrained in ~1 s, recall on the next unseen day **0.44 → 0.89**.
- Fake-merchant billing scam added from day 25: detected the same day, recall **0.61 → 0.91**.
- A model that never retrains falls to ~0.31 recall and stays there (see `drift_detection_plot.png`).

## Notes

- Backend must be running on port 8000 before the frontend can load any data (`src/api.js` points to `http://localhost:8000`).
- The live simulator streams real held-out transactions at 10/s with an inflated 20% fraud rate (so each
  200-transaction window holds ~40 fraud cases), injects the new scams in stages 2 and 3, and assumes fraud
  labels arrive at the end of each window. Pressing **Start** always resets to the base model.
- A live retrain also changes the model used by SecureBank and the prediction tester, until the next Start.
- `.env` is git-ignored by convention — never commit or share your real database password.
- Re-running `seed_data.py` is safe; it clears and re-inserts the drift/retrain tables each time.
- Old v3 results are kept in `old_v3_results/` for comparison.
