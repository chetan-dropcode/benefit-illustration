// src/App.jsx
import { useState, useEffect } from 'react'
import Auth from './components/Auth'
import PolicyForm from './components/PolicyForm'
import IllustrationTable from './components/IllustrationTable'
import History from './components/History'

export default function App() {
  const [user, setUser]     = useState(null)
  const [result, setResult] = useState(null)
  const [tab, setTab]       = useState('calc')
  const [historyKey, setHistoryKey] = useState(0)
  const [ready, setReady]   = useState(false)  // wait for localStorage check

  // Restore session on page load — check token BEFORE rendering anything
  useEffect(() => {
    const token = localStorage.getItem('token')
    const email = localStorage.getItem('email')
    if (token && email) setUser(email)
    setReady(true)  // now safe to render
  }, [])

  const handleLogin = (email) => {
    // Small delay ensures token is in localStorage before any child renders
    setTimeout(() => setUser(email), 50)
  }

  const handleLogout = () => {
    localStorage.removeItem('token')
    localStorage.removeItem('email')
    setUser(null)
    setResult(null)
    setTab('calc')
  }

  const handleResult = (data) => {
    setResult(data)
    setHistoryKey(k => k + 1)
  }

  // Don't render until we've checked localStorage (avoids flash + premature API calls)
  if (!ready) return null

  if (!user) return <Auth onLogin={handleLogin} />

  return (
    <div className="app">
      <nav className="navbar">
        <h1>🏦 Benefit Illustration Module</h1>
        <div className="nav-right">
          <span className="user-email">{user}</span>
          <button className="btn btn-sm" onClick={handleLogout}>Logout</button>
        </div>
      </nav>

      <main className="main">
        {/* Tab switcher — only shown when not viewing a result */}
        {!result && (
          <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.5rem' }}>
            {[
              { key: 'calc',    label: '🔢 New Calculation' },
              { key: 'history', label: '📁 History' },
            ].map(t => (
              <button key={t.key} onClick={() => setTab(t.key)}
                style={{
                  padding: '0.5rem 1.25rem', borderRadius: 8,
                  border: 'none', fontWeight: 600, fontSize: '0.9rem', cursor: 'pointer',
                  background: tab === t.key ? '#0f3460' : 'white',
                  color: tab === t.key ? 'white' : '#555',
                  boxShadow: '0 1px 4px rgba(0,0,0,0.1)',
                }}>
                {t.label}
              </button>
            ))}
          </div>
        )}

        {result ? (
          <IllustrationTable data={result} onBack={() => setResult(null)} />
        ) : tab === 'calc' ? (
          <PolicyForm onResult={handleResult} />
        ) : (
          // History only mounts when tab === 'history' — avoids premature API calls
          <History key={historyKey} onLoad={setResult} />
        )}
      </main>
    </div>
  )
}