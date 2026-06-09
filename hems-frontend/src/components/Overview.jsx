import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, CartesianGrid,
} from 'recharts'
import {
  ALGO_MEANS, SAVING_PCT, STRATEGY_COLORS, ALL_ALGOS,
} from '../data/dashboardData'

const GROUPS = [
  { color: '#D85A30', name: 'Baseline (no battery / rule-based)' },
  { color: '#888780', name: 'Reactive (R)' },
  { color: '#378ADD', name: 'Vanilla (V)' },
  { color: '#1D9E75', name: 'Noise-trained (N)' },
  { color: '#639922', name: 'Interval (I)' },
]

function CostTooltip({ active, payload }) {
  if (!active || !payload || !payload.length) return null
  const d = payload[0].payload
  return (
    <div className="card" style={{ margin: 0, padding: '10px 14px' }}>
      <strong>{d.agent}</strong>
      <div>AUD {d.cost.toLocaleString(undefined, { maximumFractionDigits: 0 })}/yr</div>
      <div style={{ color: 'var(--muted)' }}>{d.saving.toFixed(2)}% saving</div>
    </div>
  )
}

export default function Overview() {
  const data = ALL_ALGOS
    .map(a => ({ agent: a, cost: ALGO_MEANS[a], saving: SAVING_PCT[a] }))
    .sort((x, y) => x.cost - y.cost)

  return (
    <div className="page">
      <h2>Overview</h2>
      <p className="subtitle">Mean annual electricity cost across all test households, by agent.</p>

      <div className="hero">
        <div className="label">Best agent</div>
        <div className="big">I-TD3 — 36.92% saving</div>
        <div className="sub">AUD 1,263 mean annual cost (vs AUD 2,003 with no battery)</div>
      </div>

      <div className="card">
        <h3>Mean annual cost by agent (sorted ascending)</h3>
        <ResponsiveContainer width="100%" height={420}>
          <BarChart data={data} margin={{ top: 10, right: 20, left: 10, bottom: 50 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(0,0,0,0.06)" />
            <XAxis dataKey="agent" angle={-45} textAnchor="end" interval={0} height={70}
              tick={{ fontSize: 12, fill: '#73726c' }} />
            <YAxis tick={{ fontSize: 12, fill: '#73726c' }}
              label={{ value: 'AUD / year', angle: -90, position: 'insideLeft', fill: '#73726c', fontSize: 12 }} />
            <Tooltip content={<CostTooltip />} cursor={{ fill: 'rgba(0,0,0,0.04)' }} />
            <Bar dataKey="cost" radius={[4, 4, 0, 0]}>
              {data.map(d => <Cell key={d.agent} fill={STRATEGY_COLORS[d.agent]} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>

        <div className="legend-strip">
          {GROUPS.map(g => (
            <div className="legend-item" key={g.name}>
              <span className="swatch" style={{ background: g.color }} />
              {g.name}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
