import {
  RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, Legend, Tooltip, ResponsiveContainer,
} from 'recharts'
import { CLUSTER_DATA, CLUSTERS } from '../data/dashboardData'

const CLUSTER_COLORS = ['#378ADD', '#1D9E75', '#639922', '#D85A30']
const RADAR_METRICS = [
  { key: 'rule_based', label: 'Rule-based' },
  { key: 'V-TD3', label: 'Vanilla TD3' },
  { key: 'N-TD3', label: 'Noise TD3' },
  { key: 'I-TD3', label: 'Interval TD3' },
]

const savingPct = (c, agent) => {
  const base = CLUSTER_DATA[c].no_battery
  return base > 0 ? ((base - CLUSTER_DATA[c][agent]) / base) * 100 : 0
}

export default function ClusterAnalysis() {
  // Radar data: one row per metric, one series column per cluster.
  const radarData = RADAR_METRICS.map(m => {
    const row = { metric: m.label }
    CLUSTERS.forEach(c => { row[`c${c}`] = Number(savingPct(c, m.key).toFixed(2)) })
    return row
  })

  return (
    <div className="page">
      <h2>Cluster analysis</h2>
      <p className="subtitle">Households are grouped into 4 behavioural clusters. Saving % is I-TD3 vs no battery.</p>

      <div className="grid-2" style={{ marginBottom: 20 }}>
        {CLUSTERS.map(c => {
          const base = CLUSTER_DATA[c].no_battery
          const best = CLUSTER_DATA[c]['I-TD3']
          const sav = savingPct(c, 'I-TD3')
          return (
            <div className="stat-card" key={c} style={{ borderTop: `3px solid ${CLUSTER_COLORS[c]}` }}>
              <div className="k">Cluster {c}</div>
              <div className="v">{sav.toFixed(1)}% saving</div>
              <div className="srow"><span>No battery</span><span>AUD {base.toFixed(0)}</span></div>
              <div className="srow"><span>I-TD3 (best)</span><span>AUD {best.toFixed(0)}</span></div>
            </div>
          )
        })}
      </div>

      <div className="card">
        <h3>Saving % by strategy across clusters</h3>
        <ResponsiveContainer width="100%" height={420}>
          <RadarChart data={radarData} outerRadius="72%">
            <PolarGrid />
            <PolarAngleAxis dataKey="metric" tick={{ fontSize: 12, fill: '#73726c' }} />
            <PolarRadiusAxis angle={90} tick={{ fontSize: 11, fill: '#73726c' }} />
            {CLUSTERS.map(c => (
              <Radar key={c} name={`Cluster ${c}`} dataKey={`c${c}`}
                stroke={CLUSTER_COLORS[c]} fill={CLUSTER_COLORS[c]} fillOpacity={0.12} />
            ))}
            <Legend />
            <Tooltip />
          </RadarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
