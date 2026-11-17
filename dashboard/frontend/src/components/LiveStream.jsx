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

const PATTERN_NAMES = {
  real: 'Known fraud (PaySim)',
  small_transfer_ring: 'Small-value transfer ring',
  fake_merchant_billing: 'Fake-merchant billing',
}
const pct = (v) => (v === null || v === undefined ? '—' : `${Math.round(v * 100)}%`)

function RetrainPipeline({ status, retrainEvents }) {
  if (!status) return null
  const buf = status.retrain_buffer || { total: 0, legit: 0, known_fraud: 0, new_pattern_fraud: 0, new_patterns: {} }
  const last = retrainEvents.length ? retrainEvents[retrainEvents.length - 1] : null
  const newScamActive = status.active_patterns && status.active_patterns.length > 0
  const steps = [
    {
      title: '1. New scam in stream',
      on: newScamActive,
      body: newScamActive ? status.active_patterns.join(' + ') : 'Not yet — stage 1 is known fraud only',
    },
    {
      title: '2. Labelled rows → retrain buffer',
      on: buf.new_pattern_fraud > 0,
      body: (
        <>
          {buf.total}/{status.retrain_buffer_capacity} rows ·{' '}
          <strong>{buf.new_pattern_fraud} new-scam fraud</strong>
          {Object.entries(buf.new_patterns).filter(([, n]) => n > 0).map(([p, n]) => (
            <div key={p} className="pipe-sub">{PATTERN_NAMES[p] || p}: {n}</div>
          ))}
          <div className="pipe-sub">Known fraud: {buf.known_fraud} · Legit: {buf.legit}</div>
        </>
      ),
    },
    {
      title: '3. Drift alert (z-test)',
      on: status.drift_alerts > 0,
      body: status.drift_alerts > 0 ? `${status.drift_alerts} alert(s) — recall dropped significantly` : 'Waiting for a significant recall drop',
    },
    {
      title: '4. Retrain',
      on: status.retraining || !!last,
      active: status.retraining,
      body: status.retraining
        ? 'Training on replay + buffer...'
        : last
          ? `${last.training_mix ? last.training_mix.new_pattern_fraud : '?'} new-scam rows ×${last.training_mix ? last.training_mix.new_fraud_oversample + 1 : '?'} + ${last.training_mix ? last.training_mix.replay_rows.toLocaleString() : '?'} replay rows`
          : 'Not triggered yet',
    },
    {
      title: '5. Swap + validate',
      on: !!last && last.status === 'validated',
      body: last
        ? last.status === 'validated'
          ? <>Recall {fmt(last.recall_before)} → <strong>{fmt(last.recall_after)}</strong></>
          : `Swapped in ${last.version}, validating...`
        : '—',
    },
  ]
  return (
    <div className="retrain-pipeline">
      {steps.map((st, i) => (
        <div key={i} className={`pipe-step ${st.on ? 'on' : ''} ${st.active ? 'active' : ''}`}>
          <div className="pipe-title">{st.title}</div>
          <div className="pipe-body">{st.body}</div>
        </div>
      ))}
    </div>
  )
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

      <h3 style={{ marginBottom: 8 }}>Where new fraud goes: detection → retraining</h3>
      <RetrainPipeline status={status} retrainEvents={retrainEvents} />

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
                    </span>
                  )}
                  {tx.true_label && tx.pattern && tx.pattern !== 'real' && (
                    <span className="live-feed-newscam">NEW SCAM: {PATTERN_NAMES[tx.pattern] || tx.pattern}</span>
                  )}
                  {tx.true_label && tx.pattern && tx.pattern !== 'real' && (() => {
                    const used = retrainEvents.find((ev) => ev.rows_seq_from && tx.seq >= ev.rows_seq_from && tx.seq <= ev.rows_seq_to)
                    return used
                      ? <span className="live-feed-retrain used">→ used in retrain #{used.id}</span>
                      : <span className="live-feed-retrain">→ in retrain buffer</span>
                  })()}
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
              {ev.drift_window_patterns && Object.keys(ev.drift_window_patterns).length > 0 && (
                <div className="ev-block">
                  <div className="ev-block-title">Missed in drift window {ev.trained_on_window}:</div>
                  {Object.entries(ev.drift_window_patterns).map(([p, d]) => (
                    <div key={p}>{PATTERN_NAMES[p] || p}: caught {d.caught}/{d.n} ({pct(d.recall)})</div>
                  ))}
                </div>
              )}
              {ev.training_mix && (
                <div className="ev-block">
                  <div className="ev-block-title">Fed into retraining (txns #{ev.rows_seq_from}–#{ev.rows_seq_to}):</div>
                  {Object.entries(ev.training_mix.new_patterns).filter(([, n]) => n > 0).map(([p, n]) => (
                    <div key={p}><strong>{PATTERN_NAMES[p] || p}: {n} fraud rows</strong> (×{ev.training_mix.new_fraud_oversample + 1} oversampled)</div>
                  ))}
                  <div>Known fraud: {ev.training_mix.known_fraud} · Legit: {ev.training_mix.legit}</div>
                  <div>+ {ev.training_mix.replay_rows.toLocaleString()} replay rows (original training data)</div>
                </div>
              )}
              {ev.pattern_recall && (
                <div className="ev-block">
                  <div className="ev-block-title">Catch rate per fraud type, old → new model (window {ev.tested_on_window}):</div>
                  {Object.entries(ev.pattern_recall).map(([p, d]) => (
                    <div key={p}>{PATTERN_NAMES[p] || p}: {pct(d.before)} → <strong>{pct(d.after)}</strong> <span className="muted">(n={d.n})</span></div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
