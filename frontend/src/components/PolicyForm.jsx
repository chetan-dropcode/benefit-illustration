// src/components/PolicyForm.jsx — with real-time field validation
import { useState, useMemo } from 'react'
import { calculate } from '../api'

const DEFAULTS = {
  customer_name: '',
  date_of_birth: '',
  mobile_number: '',
  gender: 'M',
  sum_assured: '',
  modal_premium: '',
  premium_frequency: 'Yearly',
  pt: '',
  ppt: '',
}

const cleanNum = (v) => String(v).replace(/[,\s]/g, '')

// Calculate ACB age from DOB string
const calcAge = (dob) => {
  if (!dob) return null
  const d = new Date(dob)
  if (isNaN(d)) return null
  const today = new Date()
  let age = today.getFullYear() - d.getFullYear()
  if (
    today.getMonth() < d.getMonth() ||
    (today.getMonth() === d.getMonth() && today.getDate() < d.getDate())
  ) age--
  return age
}

// Today's date string for max DOB
const todayStr = new Date().toISOString().split('T')[0]

// Validate each field — returns error string or ''
const validateField = (name, value, allValues) => {
  switch (name) {
    case 'customer_name':
      if (!value.trim()) return 'Name is required.'
      if (value.trim().length < 2) return 'Name must be at least 2 characters.'
      return ''

    case 'date_of_birth': {
      if (!value) return 'Date of birth is required.'
      const d = new Date(value)
      if (isNaN(d)) return 'Invalid date.'
      if (d > new Date()) return 'Date of birth cannot be in the future.'
      const age = calcAge(value)
      if (age < 23) return `Age must be at least 23. Your age: ${age}.`
      if (age > 56) return `Age must be at most 56. Your age: ${age}.`
      return ''
    }

    case 'mobile_number':
      if (!value) return 'Mobile number is required.'
      if (!/^\d{10}$/.test(value)) return 'Mobile number must be exactly 10 digits.'
      return ''

    case 'modal_premium': {
      const n = parseFloat(cleanNum(value))
      if (!value) return 'Modal premium is required.'
      if (isNaN(n) || n <= 0) return 'Enter a valid number.'
      if (n < 10000) return `Premium too low. Min: ₹10,000. Got: ₹${n.toLocaleString('en-IN')}.`
      if (n > 50000) return `Premium too high. Max: ₹50,000. Got: ₹${n.toLocaleString('en-IN')}.`
      return ''
    }

    case 'sum_assured': {
      if (!value) return 'Sum Assured is required.'
      const sa  = parseFloat(cleanNum(value))
      const pre = parseFloat(cleanNum(allValues.modal_premium))
      if (isNaN(sa) || sa <= 0) return 'Enter a valid number.'
      if (sa > 5000000) return `Max Sum Assured is ₹50,00,000.`
      if (!isNaN(pre) && pre > 0 && sa < pre * 10)
        return `Must be ≥ 10× Premium (₹${(pre * 10).toLocaleString('en-IN')}).`
      return ''
    }

    case 'pt': {
      const n = parseInt(value)
      if (!value) return 'Policy Term is required.'
      if (isNaN(n)) return 'Enter a valid number.'
      if (n < 10) return 'PT must be at least 10 years.'
      if (n > 20) return 'PT must be at most 20 years.'
      const ppt = parseInt(allValues.ppt)
      if (!isNaN(ppt) && n <= ppt) return `PT must be greater than PPT (${ppt}).`
      return ''
    }

    case 'ppt': {
      const n = parseInt(value)
      if (!value) return 'Premium Payment Term is required.'
      if (isNaN(n)) return 'Enter a valid number.'
      if (n < 5)  return 'PPT must be at least 5 years.'
      if (n > 10) return 'PPT must be at most 10 years.'
      const pt = parseInt(allValues.pt)
      if (!isNaN(pt) && n >= pt) return `PPT must be less than PT (${pt}).`
      return ''
    }

    default:
      return ''
  }
}

// Field component with live validation feedback
function Field({ label, hint, error, touched, children }) {
  const showError = touched && error
  return (
    <div className="field">
      <label>{label}</label>
      <div style={{ position: 'relative' }}>
        {children}
        {touched && (
          <span style={{
            position: 'absolute', right: 10, top: '50%', transform: 'translateY(-50%)',
            fontSize: '1rem',
          }}>
            {error ? '✗' : '✓'}
          </span>
        )}
      </div>
      {showError
        ? <span style={{ fontSize: '0.75rem', color: '#c0392b', marginTop: '0.2rem' }}>{error}</span>
        : hint
          ? <span style={{ fontSize: '0.75rem', color: '#888', marginTop: '0.2rem' }}>{hint}</span>
          : null
      }
    </div>
  )
}

// Input style depending on validation state
const inputStyle = (touched, error) => ({
  paddingRight: touched ? '2rem' : undefined,
  borderColor: touched ? (error ? '#e74c3c' : '#27ae60') : undefined,
  background: touched ? (error ? '#fff8f8' : '#f0fff4') : undefined,
})

export default function PolicyForm({ onResult }) {
  const [form, setForm]         = useState(DEFAULTS)
  const [touched, setTouched]   = useState({})
  const [loading, setLoading]   = useState(false)
  const [serverErrors, setServerErrors] = useState([])

  // Compute all field errors live
  const fieldErrors = useMemo(() => {
    const keys = Object.keys(DEFAULTS).filter(k => k !== 'gender' && k !== 'premium_frequency')
    const errs = {}
    keys.forEach(k => { errs[k] = validateField(k, form[k], form) })
    return errs
  }, [form])

  const isFormValid = Object.values(fieldErrors).every(e => e === '')

  const touch = (name) => setTouched(t => ({ ...t, [name]: true }))
  const touchAll = () => {
    const all = {}
    Object.keys(DEFAULTS).forEach(k => { all[k] = true })
    setTouched(all)
  }

  const set = (k, v) => {
    setForm(f => ({ ...f, [k]: v }))
    // Re-validate PT/PPT together when either changes
    if (k === 'pt' || k === 'ppt') setTouched(t => ({ ...t, pt: true, ppt: true }))
    // Re-validate SA when premium changes
    if (k === 'modal_premium') setTouched(t => ({ ...t, sum_assured: !!form.sum_assured }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    touchAll()
    setServerErrors([])

    if (!isFormValid) return  // don't submit if client errors exist

    setLoading(true)
    try {
      const res = await calculate({
        ...form,
        sum_assured:   parseFloat(cleanNum(form.sum_assured)),
        modal_premium: parseFloat(cleanNum(form.modal_premium)),
        pt:  parseInt(form.pt),
        ppt: parseInt(form.ppt),
      })
      onResult(res.data)
    } catch (err) {
      const detail = err.response?.data?.detail
      if (detail?.errors)         setServerErrors(detail.errors)
      else if (Array.isArray(detail)) setServerErrors(detail.map(d => d.msg || JSON.stringify(d)))
      else if (typeof detail === 'string') setServerErrors([detail])
      else setServerErrors(['Calculation failed. Please check your inputs.'])
    } finally {
      setLoading(false)
    }
  }

  const age = calcAge(form.date_of_birth)

  return (
    <div className="card">
      <h2>📋 Policy Inputs</h2>

      {serverErrors.length > 0 && (
        <div className="alert alert-error">
          <strong>Server validation errors:</strong>
          {serverErrors.map((e, i) => <div key={i} style={{ marginTop: '0.25rem' }}>• {e}</div>)}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate>

        {/* ── Customer Details ─────────────────────────── */}
        <p style={sectionLabel}>Customer Details</p>
        <div className="form-grid" style={{ marginBottom: '1.5rem' }}>

          <Field label="Customer Name" error={fieldErrors.customer_name} touched={touched.customer_name}>
            <input
              placeholder="Full name" value={form.customer_name}
              style={inputStyle(touched.customer_name, fieldErrors.customer_name)}
              onChange={e => set('customer_name', e.target.value)}
              onBlur={() => touch('customer_name')}
            />
          </Field>

          <Field
            label="Date of Birth"
            hint={age !== null && !fieldErrors.date_of_birth ? `ACB Age: ${age} years ✓` : 'Age must be 23–56 years'}
            error={fieldErrors.date_of_birth}
            touched={touched.date_of_birth}
          >
            <input
              type="date" value={form.date_of_birth} max={todayStr}
              style={inputStyle(touched.date_of_birth, fieldErrors.date_of_birth)}
              onChange={e => set('date_of_birth', e.target.value)}
              onBlur={() => touch('date_of_birth')}
            />
          </Field>

          <Field label="Mobile Number" hint="10-digit number" error={fieldErrors.mobile_number} touched={touched.mobile_number}>
            <input
              placeholder="10-digit mobile" value={form.mobile_number}
              maxLength={10}
              style={inputStyle(touched.mobile_number, fieldErrors.mobile_number)}
              onChange={e => set('mobile_number', e.target.value.replace(/\D/g, ''))}
              onBlur={() => touch('mobile_number')}
            />
          </Field>

          <div className="field">
            <label>Gender</label>
            <select value={form.gender} onChange={e => set('gender', e.target.value)}>
              <option value="M">Male</option>
              <option value="F">Female</option>
            </select>
          </div>
        </div>

        {/* ── Policy Details ───────────────────────────── */}
        <p style={sectionLabel}>Policy Details</p>
        <div className="form-grid" style={{ marginBottom: '1.5rem' }}>

          <Field
            label="Sum Assured (₹)"
            hint="Must be ≥ 10× Premium and ≤ ₹50,00,000"
            error={fieldErrors.sum_assured}
            touched={touched.sum_assured}
          >
            <input
              placeholder="e.g. 1200000" value={form.sum_assured}
              style={inputStyle(touched.sum_assured, fieldErrors.sum_assured)}
              onChange={e => set('sum_assured', e.target.value)}
              onBlur={() => touch('sum_assured')}
            />
          </Field>

          <Field
            label="Modal Premium (₹)"
            hint="Range: ₹10,000 – ₹50,000"
            error={fieldErrors.modal_premium}
            touched={touched.modal_premium}
          >
            <input
              placeholder="e.g. 30000" value={form.modal_premium}
              style={inputStyle(touched.modal_premium, fieldErrors.modal_premium)}
              onChange={e => set('modal_premium', e.target.value)}
              onBlur={() => touch('modal_premium')}
            />
          </Field>

          <div className="field">
            <label>Premium Frequency</label>
            <select value={form.premium_frequency}
              onChange={e => set('premium_frequency', e.target.value)}>
              <option value="Yearly">Yearly</option>
              <option value="Half-Yearly">Half-Yearly</option>
              <option value="Monthly">Monthly</option>
            </select>
          </div>

          <Field
            label="Policy Term — PT (years)"
            hint="Range: 10 – 20 years"
            error={fieldErrors.pt}
            touched={touched.pt}
          >
            <input
              type="number" min="10" max="20" placeholder="10 – 20"
              value={form.pt}
              style={inputStyle(touched.pt, fieldErrors.pt)}
              onChange={e => set('pt', e.target.value)}
              onBlur={() => touch('pt')}
            />
          </Field>

          <Field
            label="Premium Payment Term — PPT (years)"
            hint="Range: 5 – 10 years · Must be less than PT"
            error={fieldErrors.ppt}
            touched={touched.ppt}
          >
            <input
              type="number" min="5" max="10" placeholder="5 – 10"
              value={form.ppt}
              style={inputStyle(touched.ppt, fieldErrors.ppt)}
              onChange={e => set('ppt', e.target.value)}
              onBlur={() => touch('ppt')}
            />
          </Field>
        </div>

        {/* ── Submit ───────────────────────────────────── */}
        <button
          className="btn btn-primary"
          type="submit"
          disabled={loading}
          style={{ marginTop: '0.5rem', opacity: loading ? 0.7 : 1 }}
        >
          {loading ? '⏳ Calculating...' : '🔢 Generate Illustration'}
        </button>

        {/* Show form-level validation summary if submitted with errors */}
        {Object.values(touched).some(Boolean) && !isFormValid && (
          <div style={{ marginTop: '0.75rem', fontSize: '0.82rem', color: '#c0392b' }}>
            ⚠ Please fix the highlighted fields before submitting.
          </div>
        )}
      </form>
    </div>
  )
}

const sectionLabel = {
  fontSize: '0.82rem', fontWeight: 700, color: '#666',
  textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: '0.75rem',
}