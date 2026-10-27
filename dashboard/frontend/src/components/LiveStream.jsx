import { useEffect, useRef, useState } from 'react'
import Chart from 'chart.js/auto'
import {
  startSimulator, stopSimulator, getSimulatorStatus,
  getSimulatorFeed, getDriftWindows, getRetrainEvents,
} from '../simulatorApi.js'

const STAGE_LABELS = {
  baseline: 'Stage 1 — Real held-out transactions',
  drift1: 'Stage 2 — New scam: small-value transfer ring',
  drift2: 'Stage 3 — Another new scam: fake-merchant billing',
}

const fmt = (v, digits = 2) => (v === null || v === undefined ? '—' : Number(v).toFixed(digits))

export default function LiveStream() {
  const [status, setStatus] = useState(null)
  const [feed, setFeed] = useState([])
  const [retrainEvents, setRetrainEvents] = useState([])
  const [error, setError] = useState(null)
  const canvasRef = useRef(null)
  const chartRef = useRef(null)

  const refreshAll = async () => {
    try {
      const [s, f, w, r] = await Promise.all([
        getSimulatorStatus(), getSimulatorFeed(), getDriftWindows(50), getRetrainEvents(20),
      ])
      setStatus(s)
      setFeed(f.transactions)
      setRetrainEvents(r.events)
      drawChart(w.windows)
      setError(null)
    } catch (e) {
      setError(e.message)
    }
  }

  useEffect(() => {
    refreshAll()
    const interval = setInterval(refreshAll, 2000)
    return () => clearInterval(interval)
  }, [])

  const drawChart = (windows) => {
    if (!canvasRef.current) return
    const labels = windows.map((w) => w.window_seq)
    const recall = windows.map((w) => (w.recall !== null ? Number(w.recall) : null))
    const precision = windows.map((w) => (w.precision !== null ? Number(w.precision) : null))
    const reference = windows.map((w) => (w.rolling_avg_recall !== null ? Number(w.rolling_avg_recall) : null))
    const alerts = windows.map((w) => (w.drift_detected ? Number(w.recall) : null))

    if (chartRef.current) chartRef.current.destroy()
    chartRef.current = new Chart(canvasRef.current, {
      type: 'line',
      data: {
        labels,
        datasets: [
          { label: 'Recall (this window)', data: recall, borderColor: '#1a1a1a', backgroundColor: 'transparent', tension: 0.25, pointRadius: 3 },
          { label: 'Reference recall (last windows, same model)', data: reference, borderColor: '#999', borderDash: [5, 5], backgroundColor: 'transparent', tension: 0.25, pointRadius: 0 },
          { label: 'Precision', data: precision, borderColor: '#c9c3c2', backgroundColor: 'transparent', tension: 0.25, pointRadius: 2 },
          { label: 'Drift Alert', data: alerts, borderColor: '#BB2821', backgroundColor: '#BB2821', pointRadius: 8, pointStyle: 'crossRot', showLine: false },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        plugins: { legend: { position: 'top' } },
        scales: {
          y: { min: 0, max: 1, title: { display: true, text: 'Recall' } },
          x: { title: { display: true, text: 'Window #' } },
        },
      },
    })
  }

  const handleStart = async () => { await startSimulator(); refreshAll() }
  const handleStop = async () => { await stopSimulator(); refreshAll() }

  return (
    <section>
      <h2>Live Stream Simulator</h2>
      <p className="desc">
        Streams real PaySim transactions the model has never seen, then mixes in new scam types the
        model was never trained on. Recall is measured on every window of {status ? status.window_size : 200}{' '}
        transactions; when it drops significantly below the reference (z-test), a drift alert fires and
        the model retrains itself on the new pattern plus a replay of its original training data, then
        swaps in without a restart. Each retrain is validated on the next unseen window.
      </p>

      {error && <p className="status-msg error">{error}</p>}

      <div className="live-controls">
        {status && !status.running && (
          <button className="primary" onClick={handleStart}>Start Simulation</button>
        )}
        {status && status.running && (
          <button className="secondary" onClick={handleStop}>Stop Simulation</button>
        )}
        {status && (
          <div className="live-status-chips">
            <span className="chip">{STAGE_LABELS[status.stage] || status.stage}</span>
            <span className="chip">{status.transactions_generated} transactions</span>
            <span className="chip">Model: {status.model_version}</span>
            <span className="chip">Window {status.window_seq}</span>
            {!status.replay_buffer_ready && <span className="chip warn">Preparing reference data...</span>}
          </div>
        )}
      </div>

      {status && status.retraining && (
        <div className="retrain-banner">
          Retraining model on the new pattern — predictions continue with the current model in the meantime...
        </div>
      )}

      {status && !status.running && status.transactions_generated > 0 && (
        <div className="retrain-banner">
          {status.finished
            ? `Simulation finished after ${status.max_windows} windows.`
            : 'Simulation stopped.'}{' '}
          The adapted model has been retired and the base model restored, so the SecureBank and Analyst
          tabs behave normally again. Press Start to run the scenario again.
        </div>
      )}

      {status && status.last_retrain_info && !status.retraining && (
        <div className="retrain-banner done">
          Last retrain: {status.last_retrain_info.reason} — completed in {status.last_retrain_info.elapsed_sec}s
          using {status.last_retrain_info.training_rows.toLocaleString()} rows
          (now running <strong>{status.last_retrain_info.version}</strong>).{' '}
          {status.last_retrain_info.status === 'validated'
            ? <>Validated on the next unseen window: recall {fmt(status.last_retrain_info.recall_before)} → <strong>{fmt(status.last_retrain_info.recall_after)}</strong>.</>
            : 'Validating on the next window...'}
        </div>
      )}

      <div className="chart-wrap" style={{ marginTop: 16 }}>
        <canvas ref={canvasRef}></canvas>
      </div>

      <div className="live-grid">
        <div className="live-feed">
          <h3>Live Transaction Feed</h3>
          <div className="live-feed-list">
            {feed.length === 0 && <p className="status-msg">No transactions yet — click Start.</p>}
            {feed.map((tx) => (
              <div key={tx.seq} className={`live-feed-row ${tx.true_label ? 'true-fraud' : ''}`}>
                <div className="live-feed-main">
                  <span className="live-feed-seq">#{tx.seq}</span>
                  <span className="live-feed-type">{tx.transaction_type}</span>
                  <span className="live-feed-amount">₹{Number(tx.amount).toLocaleString('en-IN')}</span>
                  <span className={`live-feed-tag ${tx.predicted_label ? 'flagged' : 'clear'}`}>
                    {tx.predicted_label ? 'Flagged' : 'Cleared'}
                  </span>
                  {tx.true_label && (
                    <span className={`live-feed-truth ${tx.predicted_label ? 'caught' : 'missed'}`}>
                      {tx.predicted_label ? '(true fraud — caught)' : '(true fraud — MISSED)'}
                      {tx.pattern && tx.pattern !== 'real' ? ' · new scam' : ''}
                    </span>
                  )}
                </div>
                {tx.predicted_label && tx.reasons && tx.reasons.length > 0 && (
                  <ul className="live-feed-reasons">
                    {tx.reasons.map((r, i) => <li key={i}>{r}</li>)}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="live-retrains">
          <h3>Retrain Events</h3>
          {retrainEvents.length === 0 && <p className="status-msg">No retraining events yet.</p>}
          {retrainEvents.map((ev) => (
            <div key={ev.id} className="retrain-event-card">
              <div>Drift in window {ev.trained_on_window} → validated on {ev.tested_on_window ?? '(next window)'}</div>
              <div>Recall: {fmt(ev.recall_before)} → <strong>{fmt(ev.recall_after)}</strong></div>
              <div>Precision: {fmt(ev.precision_before)} → {fmt(ev.precision_after)}</div>
              <div>Retrain time: {fmt(ev.elapsed_sec, 1)}s · {ev.training_rows.toLocaleString()} rows</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
