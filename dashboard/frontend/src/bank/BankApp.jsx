import { useState } from 'react'
import Login from './Login.jsx'
import Home from './Home.jsx'
import SendMoney from './SendMoney.jsx'
import ResultModal from './ResultModal.jsx'

export default function BankApp() {
  const [loggedIn, setLoggedIn] = useState(false)
  const [view, setView] = useState('home') // 'home' | 'send'
  const [result, setResult] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)

  if (!loggedIn) {
    return <Login onLogin={() => setLoggedIn(true)} />
  }

  return (
    <div className="bank-shell">
      <div className="bank-topbar">
        <span className="bank-logo-small">SecureBank</span>
        <button className="bank-logout" onClick={() => setLoggedIn(false)}>Log Out</button>
      </div>

      {view === 'home' && (
        <Home refreshKey={refreshKey} onSendMoney={() => setView('send')} />
      )}

      {view === 'send' && (
        <SendMoney
          onCancel={() => setView('home')}
          onDone={(res) => {
            setResult(res)
            setView('home')
            setRefreshKey((k) => k + 1)
          }}
        />
      )}

      {result && (
        <ResultModal result={result} onClose={() => setResult(null)} />
      )}
    </div>
  )
}
