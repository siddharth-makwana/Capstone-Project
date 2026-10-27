import { useState } from 'react'
import MetricsOverview from './components/MetricsOverview.jsx'
import PredictionTester from './components/PredictionTester.jsx'
import DriftMonitor from './components/DriftMonitor.jsx'
import RetrainHistory from './components/RetrainHistory.jsx'
import LiveStream from './components/LiveStream.jsx'
import BankApp from './bank/BankApp.jsx'

export default function App() {
  const [tab, setTab] = useState('bank') // 'bank' | 'live' | 'analyst'

  return (
    <>
      <header>
        <h1>DriftSentry</h1>
        <p>Concept Drift Aware Continual Learning for Evolving Transaction Fraud Detection</p>
        <div className="tab-switcher">
          <button className={tab === 'bank' ? 'active' : ''} onClick={() => setTab('bank')}>
            SecureBank Demo
          </button>
          <button className={tab === 'live' ? 'active' : ''} onClick={() => setTab('live')}>
            Live Drift Simulator
          </button>
          <button className={tab === 'analyst' ? 'active' : ''} onClick={() => setTab('analyst')}>
            Analyst / Model Dashboard
          </button>
        </div>
      </header>

      {tab === 'bank' && <BankApp />}

      {tab === 'live' && (
        <div className="container">
          <LiveStream />
        </div>
      )}

      {tab === 'analyst' && (
        <div className="container">
          <MetricsOverview />
          <PredictionTester />
          <DriftMonitor />
          <RetrainHistory />
        </div>
      )}
    </>
  )
}
