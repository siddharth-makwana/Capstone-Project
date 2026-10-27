const API_BASE = 'http://localhost:8000'

async function handle(res) {
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `Request failed (${res.status})`)
  }
  return res.json()
}

export const getBankProfile = () => fetch(`${API_BASE}/bank/profile`).then(handle)
export const getBankAccounts = () => fetch(`${API_BASE}/bank/accounts`).then(handle)
export const getBankTransactions = () => fetch(`${API_BASE}/bank/transactions`).then(handle)

export const sendMoney = (payload) =>
  fetch(`${API_BASE}/bank/send-money`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }).then(handle)
