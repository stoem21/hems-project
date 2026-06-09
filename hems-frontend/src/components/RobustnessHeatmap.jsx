import { useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend,
} from 'recharts'
import {
  ROBUSTNESS, NO_ERR_MEANS, ERR_ALGOS, ERROR_TYPES, ERROR_PCTS, STRATEGY_COLORS,
} from '../data/dashboardData'

const ERROR_LABELS = {
  noise: 'Noise', drift_p: 'Drift +', drift_n: 'Drift −', bias_p: 'Bias +', bias_n: 'Bias −',
}

// Map a degradation fraction to a green→yellow→red background colour.
function degradeColor(pctChange) {
  // pctChange: positive = worse (higher cost). Clamp to [-2, +6]% for the scale.
  const t = Math.max(0, Math.min(1, (pctChange + 2) / 8))
  const hue = (1 - t) * 130 // 130=green -> 0=red
  return `hsl(${hue}, 62%, 72%)`
}

export default function RobustnessHeatmap() {
  const [agent, setAgent] = useState('I-TD3')
  const base = NO_ERR_MEANS[agent]
  const grid = ROBUSTNESS[agent]
  const [lineError, setLineError] = useState('bias_n')

  // Line chart: cost vs severity for all 9 agents on the selected error type.
  const lineData = ERROR_PCTS.map(p => {
    const row = { severity: `${parseFloat(p)}%` }
    ERR_ALGOS.forEach(a => { row[a] = ROBUSTNESS[a][lineError][p] })
    return row
  })

  return (
    <div className="page">
      <h2>Robustness heatmap</h2>
      <p className="subtitle">Mean cost under injected forecast error. Greener = more robust, redder = more degradation.</p>

      <div className="card">
        <div className="field" style={{ maxWidth: 220, marginBottom: 18 }}>
          <label htmlFor="agent">Agent</label>
          <select id="agent" value={agent} onChange={e => setAgent(e.target.value)}>
            {ERR_ALGOS.map(a => <option key={a} value={a}>{a}</option>)}
          </select>
        </div>

        <div className="heatmap">
          <table>
            <thead>
              <tr>
                <th></th>
                {ERROR_PCTS.map(p => <th key={p}>{parseFloat(p)}%</th>)}
              </tr>
            </thead>
            <tbody>
              {ERROR_TYPES.map(et => (
                <tr key={et}>
                  <td className="rowhead">{ERROR_LABELS[et]}</td>
                  {ERROR_PCTS.map(p => {
                    const cost = grid[et][p]
                    const change = ((cost - base) / base) * 100
                    return (
                      <td key={p} style={{ background: degradeColor(change) }}
                        title={`${change >= 0 ? '+' : ''}${change.toFixed(2)}% vs clean`}>
                        {cost.toFixed(0)}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="subtitle" style={{ margin: '12px 0 0' }}>
          Clean (no error) mean for {agent}: AUD {base.toFixed(0)}
        </p>
      </div>

      <div className="card">
        <div className="field" style={{ maxWidth: 220, marginBottom: 16 }}>
          <label htmlFor="lineErr">Compare all agents on error type</label>
          <select id="lineErr" value={lineError} onChange={e => setLineError(e.target.value)}>
            {ERROR_TYPES.map(et => <option key={et} value={et}>{ERROR_LABELS[et]}</option>)}
          </select>
        </div>
        <ResponsiveContainer width="100%" height={340}>
          <LineChart data={lineData} margin={{ top: 10, right: 20, left: 10, bottom: 10 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(0,0,0,0.06)" />
            <XAxis dataKey="severity" tick={{ fontSize: 12, fill: '#73726c' }} />
            <YAxis domain={['auto', 'auto']} tick={{ fontSize: 12, fill: '#73726c' }}
              label={{ value: 'AUD / year', angle: -90, position: 'insideLeft', fill: '#73726c', fontSize: 12 }} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            {ERR_ALGOS.map(a => (
              <Line key={a} type="monotone" dataKey={a} stroke={STRATEGY_COLORS[a]}
                strokeWidth={a === agent ? 3 : 1.4} dot={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
