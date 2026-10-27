import { useEffect, useRef, useState } from 'react'
import Chart from 'chart.js/auto'
import { getDriftHistory } from '../api.js'

export default function DriftMonitor() {
  const canvasRef = useRef(null)
  const chartRef = useRef(null)
  const [error, setError] = useState(null)
  const [count, setCount] = useState(null)

  useEffect(() => {
    // React StrictMode (dev) runs this effect twice; ignore the first run's response so only
    // one chart is ever created on the canvas (two racing fetches used to leave it blank).
    let cancelled = false
    getDriftHistory()
      .then((data) => {
        if (cancelled) return
        setCount(data.count)
        const windows = data.windows.map((w) => w.window_id)
        const recall = data.windows.map((w) => Number(w.recall))
        const rollingAvg = data.windows.map((w) => (w.rolling_avg_recall !== null ? Number(w.rolling_avg_recall) : null))
        const alerts = data.windows.map((w) => (w.drift_detected ? Number(w.recall) : null))

        if (chartRef.current) chartRef.current.destroy()
        chartRef.current = new Chart(canvasRef.current, {
          type: 'line',
          data: {
            labels: windows,
            datasets: [
              { label: 'Actual Recall', data: recall, borderColor: '#1a1a1a', backgroundColor: 'transparent', tension: 0.25, pointRadius: 3 },
              { label: 'Reference recall', data: rollingAvg, borderColor: '#999', borderDash: [5, 5], backgroundColor: 'transparent', tension: 0.25, pointRadius: 0 },
              { label: 'Drift Alert', data: alerts, borderColor: '#BB2821', backgroundColor: '#BB2821', pointRadius: 8, pointStyle: 'crossRot', showLine: false },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: 'top' } },
            scales: { y: { title: { display: true, text: 'Recall' } }, x: { title: { display: true, text: 'Time Window' } } },
          },
        })
      })
      .catch((e) => { if (!cancelled) setError(e.message) })

    return () => {
      cancelled = true
      if (chartRef.current) chartRef.current.destroy()
      chartRef.current = null
    }
  }, [])

  return (
    <section>
      <h2>Drift Detection Timeline</h2>
      <p className="desc">
        Offline experiment: recall per day of the real held-out PaySim stream, with a small-value
        transfer ring injected from day 20 and a fake-merchant billing scam from day 25. Red X markers
        show drift alerts (recall significantly below the reference, z-test), each followed by an
        automatic retrain.
      </p>
      {error && <p className="status-msg error">Could not load drift history: {error}</p>}
      {count !== null && <p className="status-msg">{count} windows loaded from database.</p>}
      <div className="chart-wrap"><canvas ref={canvasRef}></canvas></div>
    </section>
  )
}
