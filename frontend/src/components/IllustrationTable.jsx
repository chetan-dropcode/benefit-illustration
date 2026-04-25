// src/components/IllustrationTable.jsx
const fmt = (n) => n === 0 ? '—' : new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(n)
const fmtPct = (n) => `${n.toFixed(2)}%`

export default function IllustrationTable({ data, onBack }) {
  if (!data) return null

  const { illustration_id, sum_assured, modal_premium, premium_frequency,
          pt, ppt, age_at_entry, irr, rows } = data

  // Compute totals
  const totalPremium = rows.reduce((s, r) => s + r.premium, 0)
  const ptRow = rows.find(r => r.policy_year === pt)

  return (
    <div>
      {/* Summary stats */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
          <h2 style={{ margin: 0, borderBottom: 'none', paddingBottom: 0 }}>
            📊 Benefit Illustration #{illustration_id}
          </h2>
          <button className="btn btn-sm" onClick={onBack}>← New Calculation</button>
        </div>

        <div className="result-header">
          <div className="stat-box">
            <div className="label">Sum Assured</div>
            <div className="value">₹{fmt(sum_assured)}</div>
          </div>
          <div className="stat-box">
            <div className="label">Modal Premium</div>
            <div className="value">₹{fmt(modal_premium)}</div>
          </div>
          <div className="stat-box">
            <div className="label">Total Benefit</div>
            <div className="value">₹{ptRow ? fmt(ptRow.total_benefit) : '—'}</div>
          </div>
          <div className="stat-box">
            <div className="label">IRR</div>
            <div className="value irr">{irr}%</div>
          </div>
        </div>

        {/* Policy metadata */}
        <div style={{ display: 'flex', gap: '2rem', fontSize: '0.88rem', color: '#555', flexWrap: 'wrap' }}>
          <span>🎂 <strong>Age at Entry:</strong> {age_at_entry} years</span>
          <span>📅 <strong>Policy Term:</strong> {pt} years</span>
          <span>💳 <strong>Premium Term:</strong> {ppt} years</span>
          <span>🔄 <strong>Frequency:</strong> {premium_frequency}</span>
          <span>💰 <strong>Total Premium Paid:</strong> ₹{fmt(totalPremium)}</span>
        </div>
      </div>

      {/* Illustration table — matches Excel exactly */}
      <div className="card">
        <h2>Year-wise Benefit Illustration</h2>
        <div className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Policy Year</th>
                <th>Premium (₹)</th>
                <th>Sum Assured (₹)</th>
                <th>Bonus Rate</th>
                <th>Bonus Amount (₹)</th>
                <th>Total Benefit (₹)</th>
                <th>Net Cashflow (₹)</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(row => {
                const isMaturity = row.policy_year === pt
                const cf = row.net_cashflow
                return (
                  <tr key={row.policy_year} className={isMaturity ? 'highlight' : ''}>
                    <td>{row.policy_year}</td>
                    <td>{row.premium > 0 ? fmt(row.premium) : <span className="zero">—</span>}</td>
                    <td>{row.sum_assured > 0 ? fmt(row.sum_assured) : <span className="zero">—</span>}</td>
                    <td>{fmtPct(row.bonus_rate)}</td>
                    <td>{fmt(row.bonus_amount)}</td>
                    <td>{row.total_benefit > 0
                      ? <span className="positive">₹{fmt(row.total_benefit)}</span>
                      : <span className="zero">—</span>}
                    </td>
                    <td>
                      {cf > 0
                        ? <span className="positive">+₹{fmt(cf)}</span>
                        : cf < 0
                          ? <span className="negative">-₹{fmt(Math.abs(cf))}</span>
                          : <span className="zero">—</span>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <p style={{ fontSize: '0.8rem', color: '#888', marginTop: '0.75rem' }}>
          * Highlighted row (year {pt}) = maturity year · IRR computed on net cashflow series
        </p>
      </div>
    </div>
  )
}