// src/components/Auth.jsx
import { useState } from 'react'
import { login, register } from '../api'

export default function Auth({ onLogin }) {
  const [mode, setMode] = useState('login') // 'login' | 'register'
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  // Login form state
  const [loginForm, setLoginForm] = useState({ email: '', password: '' })

  // Register form state
  const [regForm, setRegForm] = useState({
    email: '', password: '', name: '',
    date_of_birth: '', mobile_number: ''
  })

  const handleLogin = async (e) => {
    e.preventDefault()
    setError(''); setLoading(true)
    try {
      const res = await login(loginForm.email, loginForm.password)
      localStorage.setItem('token', res.data.access_token)
      localStorage.setItem('email', loginForm.email)
      onLogin(loginForm.email)
    } catch (err) {
      setError(err.response?.data?.detail || 'Invalid email or password.')
    } finally {
      setLoading(false)
    }
  }

  const handleRegister = async (e) => {
    e.preventDefault()
    setError(''); setSuccess(''); setLoading(true)
    try {
      await register(regForm)
      setSuccess('Account created! Please login.')
      setMode('login')
      setLoginForm({ email: regForm.email, password: '' })
    } catch (err) {
      const detail = err.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Registration failed. Check your inputs.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-wrapper">
      <div className="auth-card">
        {mode === 'login' ? (
          <>
            <h2>Welcome back</h2>
            <p className="subtitle">Login to access the Benefit Illustration Module</p>

            {error && <div className="alert alert-error">{error}</div>}
            {success && <div className="alert alert-success">{success}</div>}

            <form onSubmit={handleLogin}>
              <div className="form-grid single">
                <div className="field">
                  <label>Email</label>
                  <input
                    type="email" required placeholder="you@example.com"
                    value={loginForm.email}
                    onChange={e => setLoginForm({ ...loginForm, email: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label>Password</label>
                  <input
                    type="password" required placeholder="••••••••"
                    value={loginForm.password}
                    onChange={e => setLoginForm({ ...loginForm, password: e.target.value })}
                  />
                </div>
              </div>
              <button className="btn btn-primary" type="submit" disabled={loading}>
                {loading ? 'Logging in...' : 'Login'}
              </button>
            </form>

            <div className="auth-toggle">
              Don't have an account?{' '}
              <button onClick={() => { setMode('register'); setError('') }}>Register</button>
            </div>
          </>
        ) : (
          <>
            <h2>Create account</h2>
            <p className="subtitle">Register to start generating benefit illustrations</p>

            {error && <div className="alert alert-error">{error}</div>}

            <form onSubmit={handleRegister}>
              <div className="form-grid single">
                <div className="field">
                  <label>Full Name</label>
                  <input
                    required placeholder="Your full name"
                    value={regForm.name}
                    onChange={e => setRegForm({ ...regForm, name: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label>Email</label>
                  <input
                    type="email" required placeholder="you@example.com"
                    value={regForm.email}
                    onChange={e => setRegForm({ ...regForm, email: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label>Password</label>
                  <input
                    type="password" required placeholder="Min 8 chars, 1 uppercase, 1 digit"
                    value={regForm.password}
                    onChange={e => setRegForm({ ...regForm, password: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label>Date of Birth</label>
                  <input
                    type="date" required
                    value={regForm.date_of_birth}
                    onChange={e => setRegForm({ ...regForm, date_of_birth: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label>Mobile Number</label>
                  <input
                    required placeholder="10-digit mobile number"
                    value={regForm.mobile_number}
                    onChange={e => setRegForm({ ...regForm, mobile_number: e.target.value })}
                  />
                </div>
              </div>
              <button className="btn btn-primary" type="submit" disabled={loading}>
                {loading ? 'Creating account...' : 'Register'}
              </button>
            </form>

            <div className="auth-toggle">
              Already have an account?{' '}
              <button onClick={() => { setMode('login'); setError('') }}>Login</button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}