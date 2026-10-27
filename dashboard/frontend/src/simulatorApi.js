const API_BASE = 'http://localhost:8000'

async function handle(res) {
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Request failed (${res.status})`)
  }
  return res.json()
}

export const startSimulator = () => fetch(`${API_BASE}/simulator/start`, { method: 'POST' }).then(handle)
export const stopSimulator = () => fetch(`${API_BASE}/simulator/stop`, { method: 'POST' }).then(handle)
export const getSimulatorStatus = () => fetch(`${API_BASE}/simulator/status`).then(handle)
export const getSimulatorFeed = () => fetch(`${API_BASE}/simulator/feed`).then(handle)
export const getDriftWindows = (limit = 50) => fetch(`${API_BASE}/simulator/drift-windows?limit=${limit}`).then(handle)
export const getRetrainEvents = (limit = 20) => fetch(`${API_BASE}/simulator/retrain-events?limit=${limit}`).then(handle)
