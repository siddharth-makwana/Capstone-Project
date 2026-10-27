import { useEffect, useState } from 'react'
import { getMetrics } from '../api.js'

export default function MetricsOverview() {
  const [metrics, setMetrics] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    getMetrics().then(setMetrics).catch((e) => setError(e.message))
  }, [])

  if (error) return <p className="status-msg error">Could not load metrics: {error}</p>
  if (!metrics) return <p className="status-msg">Loading metrics...</p>

  const t07 = metrics['threshold_0.7']
  const t09 = metrics['threshold_0.9']

  return (
    <section>
      <h2>Model Performance Overview</h2>
      <p className="desc">
        Base model: <strong>{metrics.model_version}</strong>. Random forest on leakage-free features
        (amount, type, recipient history, sender history, hour of day), evaluated once on the
        chronologically held-out last 20% of PaySim. Recipient/sender balance columns are excluded:
        in PaySim they leak the fraud label.
      </p>
      {metrics.current_model_version !== metrics.model_version && (
        <p className="status-msg">
          The live model has since been retrained by the simulator
          (<strong>{metrics.current_model_version}</strong>); the cards below are the base model's test results.
        </p>
      )}
      <div className="cards">
        <div className="card">
          <div className="value">{(t07.precision * 100).toFixed(1)}%</div>
          <div className="label">Precision @ 0.7</div>
        </div>
        <div className="card">
          <div className="value">{(t07.recall * 100).toFixed(1)}%</div>
          <div className="label">Recall @ 0.7</div>
        </div>
        <div className="card">
          <div className="value">{(t09.precision * 100).toFixed(1)}%</div>
          <div className="label">Precision @ 0.9</div>
        </div>
        <div className="card">
          <div className="value">{metrics.auc_pr.toFixed(3)}</div>
          <div className="label">AUC-PR</div>
        </div>
      </div>
      {t07.recall_by_type && (
        <p className="status-msg">
          Recall @ 0.7 by fraud type — Transfers: <strong>{(t07.recall_by_type.TRANSFER * 100).toFixed(1)}%</strong>
          &nbsp;|&nbsp; Cash-outs: <strong>{(t07.recall_by_type.CASH_OUT * 100).toFixed(1)}%</strong>
        </p>
      )}
      <p className="status-msg">
        Live predictions logged so far: <strong>{metrics.live_predictions_made}</strong> &nbsp;|&nbsp;
        Flagged as fraud: <strong>{metrics.live_flagged_as_fraud}</strong>
      </p>
    </section>
  )
}
