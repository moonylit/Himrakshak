import { useCallback, useEffect, useState } from 'react'
import { getFarms, USE_MOCK } from './api.js'
import FarmMap from './components/FarmMap.jsx'
import FarmList from './components/FarmList.jsx'
import FarmForm from './components/FarmForm.jsx'
import { levelColour, levelLabel } from './farmRules.js'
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
      <h2>{farm ? [farm.name, farm.village].filter(Boolean).join(' · ') : 'अलर्ट / Alert'}</h2>
      {farm ? (
        <p>
          <span className="dot" style={{ background: levelColour(farm.lastLevel) }} aria-hidden="true" />{' '}
          {levelLabel(farm.lastLevel)}
          {farm.lastMinTempC !== null && farm.lastMinTempC !== undefined && ` · ${farm.lastMinTempC}°C`}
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

  const onCreated = (farmId) => {
    setSelectedId(farmId)
    refresh()
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <img className="logo" src="/himrakshak-logo.svg" alt="" width="40" height="40" />
          <div>
            <h1 lang="hi">हिमरक्षक <span>Himrakshak</span></h1>
            <p className="tagline">पाले की चेतावनी, हिंदी में आवाज़ के साथ · Frost alerts in Hindi voice</p>
          </div>
        </div>
        <div className="topbar-actions">
          {USE_MOCK && <span className="badge" title="VITE_API_URL is not set">Demo data</span>}
          {RunNowButton && <RunNowButton onComplete={refresh} />}
        </div>
      </header>

      <main className="layout">
        <div className="map-column">
          <FarmMap
            farms={farms}
            selectedId={selectedId}
            onSelect={setSelectedId}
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
            onSelect={setSelectedId}
            liveLows={liveLows}
          />
          {AlertCard
            ? <AlertCard farm={selectedFarm} refreshKey={refreshKey} />
            : <AlertPlaceholder farm={selectedFarm} />}
          <FarmForm draftPoint={draftPoint} onDraftChange={setDraftPoint} onCreated={onCreated} />
        </div>
      </main>

      <footer className="footer">
        <p>
          Weather data by <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo.com</a> (CC BY 4.0)
          {' · '}Built on AWS: Lambda, Step Functions, Bedrock, Polly, DynamoDB, S3, Amazon Location, Amplify
        </p>
      </footer>
    </div>
  )
}
