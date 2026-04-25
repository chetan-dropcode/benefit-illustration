// src/components/History.jsx
import { useState, useEffect } from 'react'
import { listIllustrations, getIllustration } from '../api'

const fmt = (n) => new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(n)

export default function History({ onLoad }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    listIllustrations()
      .then(r => setItems(r.data))
      .catch(() => setItems([]))
      .finally(() => setLoading(false))
  }, [])

  const handleLoad = async (id) => {
    try {
      const res = await getIllustration(id)
      onLoad(res.data)
    } catch {
      alert('Could not load illustration.')
    }
  }

  if (loading) return <div className="card"><div className="empty">Loading history...</div></div>

  return (
    <div className="card">
      <h2>📁 Previous Illustrations</h2>
      {items.length === 0 ? (
        <div className="empty">No illustrations yet. Generate one above!</div>
      ) : (
        <div className="history-list">
          {items.map(item => (
            <div className="history-item" key={item.illustration_id} onClick={() => handleLoad(item.illustration_id)}>
              <div>
                <strong>Illustration #{item.illustration_id}</strong>
                <div className="meta">
                  SA: ₹{fmt(item.sum_assured)} · PT: {item.pt}y · PPT: {item.ppt}y ·{' '}
                  {new Date(item.created_at).toLocaleString()}
                </div>
              </div>
              <div className="irr-badge">IRR {item.irr}%</div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}