const API_BASE = 'http://localhost:8000'

async function handle(res) {
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Request failed (${res.status})`)
  }
  return res.json()
}

export const getMetrics = () => fetch(`${API_BASE}/metrics`).then(handle)
export const getDriftHistory = () => fetch(`${API_BASE}/drift-history`).then(handle)
export const getRetrainLog = () => fetch(`${API_BASE}/retrain-log`).then(handle)

export const predictTransaction = (payload) =>
  fetch(`${API_BASE}/predict`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }).then(handle)
