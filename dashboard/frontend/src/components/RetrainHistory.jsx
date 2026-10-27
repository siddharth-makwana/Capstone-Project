import { useEffect, useState } from 'react'
import { getRetrainLog } from '../api.js'

const fmt = (v) => (v === null || v === undefined ? '—' : Number(v).toFixed(3))

export default function RetrainHistory() {
  const [events, setEvents] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    getRetrainLog()
      .then((data) => setEvents(data.events))
      .catch((e) => setError(e.message))
  }, [])

  return (
    <section>
      <h2>Retraining Validation History</h2>
      <p className="desc">
        Offline experiment on the real held-out PaySim days with two injected scam types. Each row: the
        model retrained on a drift-flagged window, then the old and new model both scored on the
        following <strong>unseen</strong> window (prequential evaluation — no training-on-test leakage).
      </p>
      {error && <p className="status-msg error">Could not load retrain log: {error}</p>}
      {!events && !error && <p className="status-msg">Loading...</p>}
      {events && events.length === 0 && <p className="status-msg">No retraining events yet.</p>}
      {events && events.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Trained on</th><th>Tested on</th>
              <th>Recall before</th><th>Recall after</th>
              <th>Precision before</th><th>Precision after</th>
            </tr>
          </thead>
          <tbody>
            {events.map((ev) => (
              <tr key={ev.id}>
                <td>Window {ev.trained_on_window}</td>
                <td>Window {ev.tested_on_window}</td>
                <td>{fmt(ev.recall_before)}</td>
                <td>{fmt(ev.recall_after)}</td>
                <td>{fmt(ev.precision_before)}</td>
                <td>{fmt(ev.precision_after)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
