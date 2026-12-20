import { useEffect, useState } from 'react'
import { getAlerts } from '../api'
import { cropName, formatDate, formatTemp, hasTemp, levelInk } from '../farmRules.js'

// Risk colours from ROADMAP section 4.
export const LEVEL_COLOURS = { severe: '#D32F2F', risk: '#F9A825', safe: '#2E7D32' }
const SOURCE_LABELS = {
  advisory: 'Crop advice from ICAR and IMD frost advisories',
  bedrock: 'Written by Amazon Bedrock',
}
const LEVEL_TEXT = {
  severe: { hi: 'भारी पाला', en: 'Severe frost' },
  risk: { hi: 'पाले का खतरा', en: 'Frost risk' },
  safe: { hi: 'सुरक्षित', en: 'Safe' },
}

// The bar runs from -6 to 10 °C. The level thresholds are 0 and 2 °C (section 4).
const SCALE_MIN = -6
const SCALE_MAX = 10
const at = (t) => `${Math.min(100, Math.max(0, ((t - SCALE_MIN) / (SCALE_MAX - SCALE_MIN)) * 100))}%`

function TempScale({ temp }) {
  return (
    <div className="scale" role="img" aria-label={`${temp}°C. Severe frost at 0°C or below, frost risk up to 2°C.`}>
      <div className="scale-bar" style={{ '--zero': at(0), '--two': at(2) }}>
        <span className="scale-marker" style={{ left: at(Number(temp)) }} />
      </div>
      <div className="scale-ticks" aria-hidden="true">
        <span style={{ left: '0%' }}>{formatTemp(SCALE_MIN)}°</span>
        <span style={{ left: at(0) }}>0°</span>
        <span style={{ left: at(2) }}>2°</span>
        <span style={{ left: '100%' }}>{SCALE_MAX}°</span>
      </div>
    </div>
  )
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

  let content
  if (!farmId) {
    content = <p className="muted empty"><span lang="hi">खेत चुनें</span> / Select a farm on the map or in the list.</p>
  } else if (loading) {
    content = (
      <div className="alert-loading" aria-busy="true" aria-label="Loading">
        <div className="skeleton skeleton-hero" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-line short" />
      </div>
    )
  } else if (error) {
    content = <p role="alert" className="form-error">{error}</p>
  } else if (!alert) {
    content = <p className="muted empty"><span lang="hi">अभी कोई चेतावनी नहीं</span> / No alert yet. Press Run now to check tonight’s weather.</p>
  } else {
    const level = LEVEL_TEXT[alert.level] ? alert.level : null
    const text = LEVEL_TEXT[level] || { hi: alert.level, en: '' }
    const lines = Array.isArray(alert.textHi) ? alert.textHi : []
    content = (
      <div className="alert-body">
        <div
          className={`alert-hero level-${level || 'none'}`}
          style={{ '--level': LEVEL_COLOURS[level] || '#9E9E9E', '--level-ink': levelInk(level) }}
        >
          <div className="alert-hero-top">
            <div>
              <p className="temp-caption"><span lang="hi">रात का न्यूनतम</span> / Night low</p>
              {hasTemp(alert.minTempC) && <p className="temp-value">{formatTemp(alert.minTempC)}°C</p>}
            </div>
            <span className="level-tag-solid">
              <span lang="hi">{text.hi}</span>{text.en && ` / ${text.en}`}
            </span>
          </div>
          {hasTemp(alert.minTempC) && <TempScale temp={alert.minTempC} />}
        </div>

        {lines.length > 0 && (
          <>
            <h3 className="section-label"><span lang="hi">क्या करें</span> / What to do</h3>
            <ol lang="hi" className="steps">
              {lines.map((line, i) => <li key={`${i}-${line}`}>{line}</li>)}
            </ol>
          </>
        )}

        {alert.audioUrl && (
          <div className="audio-box">
            <p className="audio-label"><span lang="hi">आवाज़ में सुनें</span> / Voice alert</p>
            <audio controls preload="none" src={alert.audioUrl} />
          </div>
        )}

        <p className="alert-meta">
          {formatDate(alert.date)} · {SOURCE_LABELS[alert.source] || 'Standard advice (fallback)'}
        </p>
      </div>
    )
  }

  return (
    <section className="card alert-card" aria-label="Frost alert">
      <header className="card-head">
        <h2>{farm ? farm.name || 'Farm' : <><span lang="hi">चेतावनी</span> / Alert</>}</h2>
        {farm && <p className="muted">{[farm.village, cropName(farm.crop)].filter(Boolean).join(' · ')}</p>}
      </header>
      {content}
    </section>
  )
}
