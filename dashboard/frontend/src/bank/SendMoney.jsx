import { useEffect, useState } from 'react'
import { getBankAccounts, sendMoney } from '../bankApi.js'

export default function SendMoney({ onDone, onCancel }) {
  const [accounts, setAccounts] = useState([])
  const [transferTypes, setTransferTypes] = useState([])
  const [recipient, setRecipient] = useState('')
  const [customRecipient, setCustomRecipient] = useState('')
  const [amount, setAmount] = useState('')
  const [transferType, setTransferType] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    getBankAccounts()
      .then((data) => {
        setAccounts(data.accounts)
        setTransferTypes(data.transfer_types)
        setTransferType(data.transfer_types[0] || '')
      })
      .catch((e) => setError(e.message))
  }, [])

  const submit = async (e) => {
    e.preventDefault()
    const recipientAccount = recipient === '__custom__' ? customRecipient.trim() : recipient
    if (!recipientAccount) {
      setError('Please choose or enter a recipient account.')
      return
    }
    setLoading(true)
    setError(null)
    try {
      const result = await sendMoney({
        recipient_account: recipientAccount,
        amount: Number(amount),
        transfer_type_label: transferType,
      })
      onDone(result)
    } catch (err) {
      setError(err.message)
      setLoading(false)
    }
  }

  return (
    <div className="bank-send">
      <h2>Send Money</h2>
      {error && <p className="status-msg error">{error}</p>}
      <form onSubmit={submit}>
        <div className="field">
          <label>Recipient</label>
          <select value={recipient} onChange={(e) => setRecipient(e.target.value)} required>
            <option value="" disabled>Select a recipient</option>
            {accounts.map((a) => (
              <option key={a.account_number} value={a.account_number}>
                {a.display_name} ({a.account_type})
              </option>
            ))}
            <option value="__custom__">Enter a new account number...</option>
          </select>
        </div>

        {recipient === '__custom__' && (
          <div className="field">
            <label>New Account Number</label>
            <input
              type="text"
              value={customRecipient}
              onChange={(e) => setCustomRecipient(e.target.value)}
              placeholder="e.g. ACC9999"
              required
            />
          </div>
        )}

        <div className="field">
          <label>Amount (₹)</label>
          <input type="number" min="1" value={amount} onChange={(e) => setAmount(e.target.value)} required />
        </div>

        <div className="field">
          <label>Transfer Type</label>
          <select value={transferType} onChange={(e) => setTransferType(e.target.value)}>
            {transferTypes.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </div>

        <div className="bank-send-actions">
          <button type="button" className="secondary" onClick={onCancel} disabled={loading}>Cancel</button>
          <button type="submit" className="primary" disabled={loading}>
            {loading ? 'Processing...' : 'Send'}
          </button>
        </div>
      </form>
    </div>
  )
}
