export default function Login({ onLogin }) {
  return (
    <div className="bank-login">
      <div className="bank-login-card">
        <div className="bank-logo">SecureBank</div>
        <p className="bank-tagline">Demo banking app — protected by DriftSentry fraud detection</p>
        <button className="primary bank-login-btn" onClick={onLogin}>
          Log In as Siddharth
        </button>
        <p className="bank-fineprint">
          This is a fictional bank built for demonstration purposes only. No real accounts,
          money, or data are involved.
        </p>
      </div>
    </div>
  )
}
