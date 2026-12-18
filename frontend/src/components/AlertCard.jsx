import { useEffect, useState } from 'react'
import { getAlerts } from '../api'

// Risk colours from ROADMAP section 4.
export const LEVEL_COLOURS = { severe: '#D32F2F', risk: '#F9A825', safe: '#2E7D32' }
const SOURCE_LABELS = {
  advisory: 'Crop advice from ICAR and IMD frost advisories',
  bedrock: 'Written by Amazon Bedrock',
}
const LEVEL_LABELS = { severe: 'Severe frost / भारी पाला', risk: 'Frost risk / पाले का खतरा', safe: 'Safe / सुरक्षित' }

const styles = {
  card: { border: '1px solid #ddd', borderRadius: 12, padding: 16, background: '#fff', fontFamily: 'inherit' },
  title: { margin: '0 0 8px', fontSize: '1rem' },
  muted: { color: '#666', margin: 0 },
  header: { display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' },
  temp: { fontSize: '3rem', fontWeight: 700, lineHeight: 1 },
  badge: { color: '#fff', borderRadius: 999, padding: '4px 12px', fontSize: '.85rem', fontWeight: 600 },
  lines: { margin: '12px 0', paddingLeft: 20, fontFamily: "'Noto Sans Devanagari', inherit", lineHeight: 1.6 },
  audio: { width: '100%', marginTop: 4 },
  meta: { fontSize: '.75rem', color: '#666', marginTop: 8 },
}

/**
 * Shows the latest alert for a farm. Fetches through api.js.
 * Props: farm ({ farmId, name, village, crop }), refreshKey (change it to reload).
 */
export default function AlertCard({ farm, refreshKey = 0 }) {
  const [alert, setAlert] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const farmId = farm?.farmId

  useEffect(() => {
    if (!farmId) return undefined
    let cancelled = false
    setLoading(true)
    setError('')
    getAlerts(farmId)
      .then((alerts) => !cancelled && setAlert(alerts[0] || null))
      .catch((err) => !cancelled && setError(err.message || 'Could not load the alert'))
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [farmId, refreshKey])

  const heading = farm ? [farm.name || 'Farm', farm.village, farm.crop].filter(Boolean).join(' · ') : 'Alert'

  let content
  if (!farmId) content = <p style={styles.muted}>Select a farm to see its alert.</p>
  else if (loading) content = <p style={styles.muted}>Loading…</p>
  else if (error) content = <p role="alert" style={{ ...styles.muted, color: '#D32F2F' }}>{error}</p>
  else if (!alert) content = <p style={styles.muted}>No alert yet</p>
  else {
    const colour = LEVEL_COLOURS[alert.level] || '#757575'
    content = (
      <>
        <div style={styles.header}>
          <span style={{ ...styles.temp, color: colour }}>{alert.minTempC}°C</span>
          <span style={{ ...styles.badge, background: colour }}>{LEVEL_LABELS[alert.level] || alert.level}</span>
        </div>
        <ol lang="hi" style={styles.lines}>
          {alert.textHi.map((line) => <li key={line}>{line}</li>)}
        </ol>
        {alert.audioUrl && <audio controls preload="none" src={alert.audioUrl} style={styles.audio} />}
        <p style={styles.meta}>
          {alert.date} · {SOURCE_LABELS[alert.source] || 'Standard advice (fallback)'}
        </p>
      </>
    )
  }

  return (
    <section style={styles.card} aria-label="Frost alert">
      <h2 style={styles.title}>{heading}</h2>
      {content}
    </section>
  )
}
