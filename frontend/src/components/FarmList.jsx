import { cropName, formatTemp, hasTemp, levelColour, levelInk, levelLabel, sortByLevel } from '../farmRules.js'
import ListenButton, { ListenText } from './ListenButton.jsx'

/** "भारी पाला / Severe frost": the English half hides on narrow phones. */
function LevelTag({ level }) {
  const [hi, en] = levelLabel(level).split(' / ')
  return (
    <span className="level-tag" style={{ color: levelInk(level) }}>
      <span lang="hi">{hi}</span>{en && <span className="level-tag-en"> / {en}</span>}
    </span>
  )
}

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
    body = <p className="muted empty"><span lang="hi">अभी कोई खेत नहीं</span> / No farms yet. Tap the map, then add one below.</p>
  } else {
    body = (
      <ul className="farm-list">
        {sortByLevel(farms).map((farm) => (
          <li key={farm.farmId} className="farm-item">
            <button
              type="button"
              className={`farm-row${farm.farmId === selectedId ? ' selected' : ''}`}
              style={{ '--level': levelColour(farm.lastLevel) }}
              aria-pressed={farm.farmId === selectedId}
              onClick={() => onSelect(farm.farmId)}
            >
              <span className="farm-main">
                <strong>{farm.name}</strong>
                <span className="muted">{[farm.village, cropName(farm.crop)].filter(Boolean).join(' · ')}</span>
                {liveLows[farm.farmId] && (
                  <span className="live" title="Live forecast from Open-Meteo for 6 PM to 8 AM">
                    आज रात{' '}
                    <b style={{ color: levelInk(liveLows[farm.farmId].level) }}>{formatTemp(liveLows[farm.farmId].minTempC)}°C</b>
                    {' '}· लाइव
                  </span>
                )}
              </span>
              <span className="farm-level">
                {hasTemp(farm.lastMinTempC) && (
                  <strong className="farm-temp" style={{ color: levelInk(farm.lastLevel) }}>{formatTemp(farm.lastMinTempC)}°</strong>
                )}
                <LevelTag level={farm.lastLevel} />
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
      <header className="card-head">
        <h2 id="farm-list-title"><span lang="hi">खेत</span> / Farms</h2>
        {farms.length > 0 && <span className="count">{farms.length}</span>}
      </header>
      {body}
    </section>
  )
}
