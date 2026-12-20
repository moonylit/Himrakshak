import { useCallback, useEffect, useRef, useState } from 'react'
import { getFarms, USE_MOCK } from './api.js'
import FarmMap from './components/FarmMap.jsx'
import FarmList from './components/FarmList.jsx'
import FarmForm from './components/FarmForm.jsx'
import TonightSummary from './components/TonightSummary.jsx'
import { formatTemp, hasTemp, levelColour, levelLabel } from './farmRules.js'
import { fetchTonightLows } from './liveForecast.js'

// AlertCard and RunNowButton are P1's (Rohan's) components. They are picked up
// automatically once they are in src/components, so this file builds with or
// without them.
const p1 = import.meta.glob('./components/{AlertCard,RunNowButton}.jsx', { eager: true })
const AlertCard = p1['./components/AlertCard.jsx']?.default
const RunNowButton = p1['./components/RunNowButton.jsx']?.default

function AlertPlaceholder({ farm }) {
  return (
    <section className="card" aria-label="Frost alert">
      <header className="card-head">
        <h2>{farm ? [farm.name, farm.village].filter(Boolean).join(' · ') : 'अलर्ट / Alert'}</h2>
      </header>
      {farm ? (
        <p>
          <span className="dot" style={{ background: levelColour(farm.lastLevel) }} aria-hidden="true" />{' '}
          {levelLabel(farm.lastLevel)}
          {hasTemp(farm.lastMinTempC) && ` · ${formatTemp(farm.lastMinTempC)}°C`}
        </p>
      ) : (
        <p className="muted">खेत चुनें / Select a farm to see its alert.</p>
      )}
    </section>
  )
}

export default function App() {
  const [farms, setFarms] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedId, setSelectedId] = useState(null)
  const [draftPoint, setDraftPoint] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const [liveLows, setLiveLows] = useState({})

  const loadFarms = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setFarms(await getFarms())
    } catch (err) {
      setError(err.message || 'Could not load farms')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadFarms() }, [loadFarms, refreshKey])

  // Tonight's live low from Open-Meteo. Optional: on failure the list just
  // shows the last alert, as before.
  const coordsKey = farms.map((f) => `${f.farmId}:${f.lat},${f.lon}`).join('|')
  useEffect(() => {
    if (!farms.length) return undefined
    let cancelled = false
    fetchTonightLows(farms)
      .then((lows) => { if (!cancelled) setLiveLows(lows) })
      .catch(() => { if (!cancelled) setLiveLows({}) })
    return () => { cancelled = true }
  }, [coordsKey]) // eslint-disable-line react-hooks/exhaustive-deps

  const selectedFarm = farms.find((f) => f.farmId === selectedId) || null
  const refresh = () => setRefreshKey((k) => k + 1)

  // On a phone the alert card sits below the map and the list, so picking a
  // farm scrolls to it. Side by side (900 px and up) it's already in view.
  const alertRef = useRef(null)
  const selectFarm = useCallback((farmId) => {
    setSelectedId(farmId)
    if (!window.matchMedia?.('(max-width: 899px)').matches) return
    const smooth = !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    requestAnimationFrame(() => {
      alertRef.current?.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'start' })
    })
  }, [])

  const onCreated = (farmId) => {
    setSelectedId(farmId)
    refresh()
  }

  return (
    <div className="app">
      <header className="hero">
        <div className="hero-inner">
          <div className="topbar">
            <div className="brand">
              <img className="logo" src="/himrakshak-logo.svg" alt="" width="40" height="40" />
              <div>
                <h1><span lang="hi">हिमरक्षक</span> <span className="brand-en">Himrakshak</span></h1>
                <p className="tagline">
                  <span lang="hi">पाले, बारिश और कोहरे की चेतावनी, आपकी भाषा में आवाज़ के साथ</span>
                  <span className="tagline-en"> / Frost, rain and fog alerts in your language, by voice, at 6 AM and 6 PM</span>
                </p>
              </div>
            </div>
            <div className="topbar-actions">
              {USE_MOCK && <span className="badge" title="VITE_API_URL is not set">Demo data</span>}
              {RunNowButton && <RunNowButton onComplete={refresh} />}
            </div>
          </div>
          <TonightSummary farms={farms} loading={loading} onSelect={selectFarm} />
        </div>
      </header>

      <main className="layout">
        <div className="map-column">
          <FarmMap
            farms={farms}
            selectedId={selectedId}
            onSelect={selectFarm}
            draftPoint={draftPoint}
            onMapClick={setDraftPoint}
          />
        </div>
        <div className="side-column">
          <FarmList
            farms={farms}
            loading={loading}
            error={error}
            onRetry={loadFarms}
            selectedId={selectedId}
            onSelect={selectFarm}
            liveLows={liveLows}
          />
          <div ref={alertRef} className="alert-anchor">
            {AlertCard
              ? <AlertCard farm={selectedFarm} refreshKey={refreshKey} />
              : <AlertPlaceholder farm={selectedFarm} />}
          </div>
          <FarmForm draftPoint={draftPoint} onDraftChange={setDraftPoint} onCreated={onCreated} />
        </div>
      </main>

      <footer className="footer">
        <p>
          Weather data by <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo.com</a> (CC BY 4.0)
          {' · '}Built on AWS: Lambda, Step Functions, Bedrock, Polly, DynamoDB, S3, Amazon Location, Amplify
          {' · '}<a href="/privacy.html">Privacy</a>
        </p>
      </footer>
    </div>
  )
}
