// src/api.js — API client with JWT interceptor and 401 auto-logout
import axios from 'axios'

const BASE = 'http://127.0.0.1:8000'

const api = axios.create({ baseURL: BASE })

// ── Attach JWT token to every request ─────────────────────────────────────
api.interceptors.request.use(cfg => {
  const token = localStorage.getItem('token')
  if (token) cfg.headers.Authorization = `Bearer ${token}`
  return cfg
})

// ── Handle 401 responses — clear session and reload to login ──────────────
api.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 401) {
      // Only clear + redirect if it's NOT the login endpoint itself
      const url = error.config?.url || ''
      if (!url.includes('/auth/login') && !url.includes('/auth/register')) {
        localStorage.removeItem('token')
        localStorage.removeItem('email')
        window.location.href = '/'
      }
    }
    return Promise.reject(error)
  }
)

// Auth
export const register = (data) =>
  api.post('/auth/register', data)

export const login = (email, password) => {
  const form = new URLSearchParams()
  form.append('username', email)
  form.append('password', password)
  return api.post('/auth/login', form, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  })
}

// Policy
export const calculate = (data)       => api.post('/policy/calculate', data)
export const getIllustration = (id)   => api.get(`/policy/illustrations/${id}`)
export const listIllustrations = ()   => api.get('/policy/illustrations')

export default api