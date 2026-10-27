import { useEffect, useState } from 'react'
import { getBankProfile, getBankTransactions } from '../bankApi.js'

export default function Home({ onSendMoney, refreshKey }) {
  const [profile, setProfile] = useState(null)
  const [transactions, setTransactions] = useState([])
  const [error, setError] = useState(null)

  useEffect(() => {
    Promise.all([getBankProfile(), getBankTransactions()])
      .then(([p, t]) => {
        setProfile(p)
        setTransactions(t.transactions)
      })
      .catch((e) => setError(e.message))
  }, [refreshKey])

  if (error) return <p className="status-msg error">Could not load account: {error}</p>
  if (!profile) return <p className="status-msg">Loading account...</p>

  return (
    <div className="bank-home">
      <div className="bank-balance-card">
        <div className="bank-balance-label">Available Balance</div>
        <div className="bank-balance-value">₹{Number(profile.balance).toLocaleString('en-IN')}</div>
        <div className="bank-account-name">{profile.display_name}'s Savings Account</div>
        <button className="primary bank-send-btn" onClick={onSendMoney}>Send Money</button>
      </div>

      <div className="bank-history">
        <h3>Recent Transactions</h3>
        {transactions.length === 0 && <p className="status-msg">No transactions yet — send your first payment.</p>}
        {transactions.map((tx) => (
          <div key={tx.id} className={`bank-tx-row ${tx.status}`}>
            <div className="bank-tx-main">
              <span className="bank-tx-name">{tx.recipient_name}</span>
              <span className="bank-tx-type">{tx.transfer_type}</span>
            </div>
            <div className="bank-tx-side">
              <span className="bank-tx-amount">₹{Number(tx.amount).toLocaleString('en-IN')}</span>
              <span className={`bank-tx-status ${tx.status}`}>
                {tx.status === 'blocked' ? 'Blocked' : 'Success'}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
