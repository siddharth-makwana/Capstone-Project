export default function ResultModal({ result, onClose }) {
  const blocked = result.status === 'blocked'
  return (
    <div className="bank-modal-overlay">
      <div className={`bank-modal ${blocked ? 'blocked' : 'success'}`}>
        <div className="bank-modal-icon">{blocked ? '⛔' : '✓'}</div>
        <h2>{blocked ? 'Transaction Blocked' : 'Transaction Successful'}</h2>
        <p className="bank-modal-message">{result.message}</p>

        {result.reasons && result.reasons.length > 0 && (
          <div className="bank-modal-reasons">
            <p className="bank-modal-reasons-title">
              {blocked ? 'Why this was blocked:' : 'Why this was approved:'}
            </p>
            <ul>
              {result.reasons.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          </div>
        )}

        <button className="primary" onClick={onClose}>
          {blocked ? 'Back to Account' : 'Done'}
        </button>
      </div>
    </div>
  )
}
