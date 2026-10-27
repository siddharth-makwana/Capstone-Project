import { useState } from 'react'
import { predictTransaction } from '../api.js'

const TRANSACTION_TYPES = ['CASH_IN', 'CASH_OUT', 'DEBIT', 'PAYMENT', 'TRANSFER']

// Default: a late-night transfer to a brand-new account — the classic account-takeover pattern
const DEFAULT_FORM = {
  amount: 250000,
  transaction_type: 'TRANSFER',
  orig_txn_count: 1,
  amount_deviation_ratio: 1.0,
  dest_fanin_count: 1,
  dest_is_new: true,
  hour_of_day: 2,
}

export default function PredictionTester() {
  const [form, setForm] = useState(DEFAULT_FORM)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const update = (key, value) => setForm((f) => ({ ...f, [key]: value }))

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const payload = {
        ...form,
        amount: Number(form.amount),
        hour_of_day: Number(form.hour_of_day),
        orig_txn_count: Number(form.orig_txn_count),
        amount_deviation_ratio: Number(form.amount_deviation_ratio),
        dest_fanin_count: Number(form.dest_fanin_count),
        dest_is_new: Boolean(form.dest_is_new),
      }
      const res = await predictTransaction(payload)
      setResult(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section>
      <h2>Live Prediction Tester</h2>
      <p className="desc">
        Enter a transaction's details and see the model's live fraud probability, decision, and the
        top reasons behind it (via SHAP). Each prediction is logged to the database.
      </p>

      <form onSubmit={submit} className="form-grid">
        <div className="field">
          <label>Amount (₹)</label>
          <input type="number" value={form.amount} onChange={(e) => update('amount', e.target.value)} required />
        </div>

        <div className="field">
          <label>Transaction Type</label>
          <select value={form.transaction_type} onChange={(e) => update('transaction_type', e.target.value)}>
            {TRANSACTION_TYPES.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </div>

        <div className="field">
          <label>Hour of Day (0–23)</label>
          <input type="number" min="0" max="23" value={form.hour_of_day} onChange={(e) => update('hour_of_day', e.target.value)} />
        </div>

        <div className="field">
          <label>Sender's Transaction Count So Far</label>
          <input type="number" min="1" value={form.orig_txn_count} onChange={(e) => update('orig_txn_count', e.target.value)} />
        </div>

        <div className="field">
          <label>Amount Deviation Ratio (vs sender's average)</label>
          <input type="number" step="0.1" value={form.amount_deviation_ratio} onChange={(e) => update('amount_deviation_ratio', e.target.value)} />
        </div>

        <div className="field">
          <label>Destination Fan-in Count (distinct senders received from)</label>
          <input type="number" min="1" value={form.dest_fanin_count} onChange={(e) => update('dest_fanin_count', e.target.value)} />
        </div>

        <div className="field checkbox">
          <input type="checkbox" checked={form.dest_is_new} onChange={(e) => update('dest_is_new', e.target.checked)} />
          <label style={{ margin: 0 }}>Destination account is brand new</label>
        </div>

        <div>
          <button type="submit" className="primary" disabled={loading}>
            {loading ? 'Predicting...' : 'Run Prediction'}
          </button>
        </div>
      </form>

      {error && <p className="status-msg error">Error: {error}</p>}

      {result && (
        <div className={`result-box ${result.predicted_label ? 'fraud' : 'legit'}`}>
          <div className="verdict">
            {result.predicted_label ? 'FLAGGED AS FRAUD' : 'CLEARED AS LEGITIMATE'}
            {' '}— probability {(result.fraud_probability * 100).toFixed(1)}% (threshold {result.threshold_used})
          </div>
          <ul>
            {result.top_reasons.map((r, i) => (
              <li key={i}>
                <strong>{r.feature}</strong> = {r.value.toFixed(2)} &rarr;{' '}
                {r.direction === 'towards_fraud' ? 'pushed towards fraud' : 'pushed away from fraud'}{' '}
                (impact {r.impact >= 0 ? '+' : ''}{r.impact.toFixed(3)})
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
