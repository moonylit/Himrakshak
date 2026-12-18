import { levelColour, levelLabel, sortByLevel } from '../farmRules.js'
import ListenButton, { ListenText } from './ListenButton.jsx'

/**
 * Farms sorted by level, severe first.
 * Props: farms, loading, error, onRetry, selectedId, onSelect(farmId),
 *        liveLows ({ [farmId]: { minTempC, level } } from Open-Meteo, may be empty)
 */
export default function FarmList({ farms, loading, error, onRetry, selectedId, onSelect, liveLows = {} }) {
  let body
  if (loading && !farms.length) {
    body = (
      <ul className="farm-list" aria-busy="true">
        {[0, 1, 2].map((i) => <li key={i} className="skeleton skeleton-row" />)}
      </ul>
    )
  } else if (error) {
    body = (
      <div role="alert" className="form-error">
        <p>खेत लोड नहीं हुए / {error}</p>
        <button type="button" className="btn" onClick={onRetry}>फिर कोशिश करें / Try again</button>
      </div>
    )
  } else if (!farms.length) {
    body = <p className="muted">अभी कोई खेत नहीं / No farms yet. Add one below.</p>
  } else {
    body = (
      <ul className="farm-list">
        {sortByLevel(farms).map((farm) => (
          <li key={farm.farmId} className="farm-item">
            <button
              type="button"
              className={`farm-row${farm.farmId === selectedId ? ' selected' : ''}`}
              aria-pressed={farm.farmId === selectedId}
              onClick={() => onSelect(farm.farmId)}
            >
              <span className="dot" style={{ background: levelColour(farm.lastLevel) }} aria-hidden="true" />
              <span className="farm-main">
                <strong>{farm.name}</strong>
                <span className="muted">{[farm.village, farm.crop].filter(Boolean).join(' · ')}</span>
                {liveLows[farm.farmId] && (
                  <span className="live" title="Live forecast from Open-Meteo for 6 PM to 8 AM">
                    आज रात <b style={{ color: levelColour(liveLows[farm.farmId].level) }}>{liveLows[farm.farmId].minTempC}°C</b> · लाइव
                  </span>
                )}
              </span>
              <span className="farm-level">
                {farm.lastMinTempC !== null && farm.lastMinTempC !== undefined && (
                  <strong style={{ color: levelColour(farm.lastLevel) }}>{farm.lastMinTempC}°C</strong>
                )}
                <span className="muted small">{levelLabel(farm.lastLevel)}</span>
              </span>
            </button>
            {farm.lastLevel && <ListenButton farm={farm} />}
            <ListenText farmId={farm.farmId} />
          </li>
        ))}
      </ul>
    )
  }

  return (
    <section className="card" aria-labelledby="farm-list-title">
      <h2 id="farm-list-title">खेत / Farms {farms.length > 0 && <span className="count">{farms.length}</span>}</h2>
      {body}
    </section>
  )
}
