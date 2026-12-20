import { LEVEL_COLOURS, NO_DATA_COLOUR, formatDate, formatTemp, hasTemp } from '../farmRules.js'

const LEVELS = [
  { key: 'severe', hi: 'भारी पाला', en: 'Severe frost' },
  { key: 'risk', hi: 'पाले का खतरा', en: 'Frost risk' },
  { key: 'safe', hi: 'सुरक्षित', en: 'Safe' },
  { key: 'none', hi: 'जाँच बाकी', en: 'Not checked' },
]

/**
 * Header strip: how many farms are at each level after the last run, and the
 * coldest farm (tap it to open its alert).
 * Props: farms, loading, onSelect(farmId)
 */
export default function TonightSummary({ farms, loading, onSelect }) {
  if (loading && !farms.length) {
    return <div className="summary summary-loading" aria-busy="true" />
  }

  const counts = { severe: 0, risk: 0, safe: 0, none: 0 }
  farms.forEach((f) => { counts[LEVEL_COLOURS[f.lastLevel] ? f.lastLevel : 'none'] += 1 })

  const coldest = farms
    .filter((f) => hasTemp(f.lastMinTempC))
    .reduce((low, f) => (low === null || Number(f.lastMinTempC) < Number(low.lastMinTempC) ? f : low), null)
  const lastDate = farms.map((f) => f.lastAlertDate).filter(Boolean).sort().at(-1)

  return (
    <section className="summary" aria-label="Farms by frost level">
      <ul className="stats">
        {LEVELS.map((l) => (
          <li key={l.key} className="stat">
            <span className="swatch" style={{ background: LEVEL_COLOURS[l.key] || NO_DATA_COLOUR }} aria-hidden="true" />
            <span className="stat-count">{counts[l.key]}</span>
            <span className="stat-label"><span lang="hi">{l.hi}</span><span className="en"> / {l.en}</span></span>
          </li>
        ))}
      </ul>

      {coldest ? (
        <button type="button" className="coldest" onClick={() => onSelect?.(coldest.farmId)}>
          <span className="coldest-label"><span lang="hi">सबसे ठंडा</span><span className="en"> / Coldest</span></span>
          <span className="coldest-temp">{formatTemp(coldest.lastMinTempC)}°C</span>
          <span className="coldest-farm">{coldest.name}{coldest.village && `, ${coldest.village}`}</span>
          {lastDate && <span className="coldest-date">{formatDate(lastDate)}</span>}
        </button>
      ) : (
        <p className="coldest-none">No checks yet. Press Run now to check every farm.</p>
      )}
    </section>
  )
}
