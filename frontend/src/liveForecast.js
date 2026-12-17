// Tonight's live low for each farm, straight from Open-Meteo (free, no key).
// Same window and thresholds as the alert engine (ROADMAP section 4):
// 6 PM to 8 AM IST, severe at 0°C or below, risk up to 2°C.
//
// Light on data: one request covers every farm, and the answer is kept for
// 30 minutes. If the request fails (offline, slow network) the app simply
// doesn't show the live line.

import { levelForTemp } from './farmRules.js'

const URL = 'https://api.open-meteo.com/v1/forecast'
const CACHE_KEY = 'himrakshak.liveForecast.v1'
const CACHE_MS = 30 * 60 * 1000
const TIMEOUT_MS = 8000
const IST_OFFSET_MS = (5 * 60 + 30) * 60 * 1000

const pad = (n) => String(n).padStart(2, '0')
const stamp = (d) => `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(d.getUTCHours())}:00`

/**
 * Tonight's window as Open-Meteo local (IST) timestamps, e.g. "2026-12-17T18:00".
 * Before 8 AM IST, "tonight" is the night that is still going on.
 */
export function nightWindow(now = new Date()) {
  const ist = new Date(now.getTime() + IST_OFFSET_MS) // read with getUTC* as IST
  const evening = new Date(Date.UTC(ist.getUTCFullYear(), ist.getUTCMonth(), ist.getUTCDate(), 18))
  if (ist.getUTCHours() < 8) evening.setUTCDate(evening.getUTCDate() - 1)
  const morning = new Date(evening.getTime() + 14 * 60 * 60 * 1000)
  return { start: stamp(evening), end: stamp(morning) }
}

/** Lowest hourly temperature inside the window, or null when there is none. */
export function tonightMin(hourly, now = new Date()) {
  const { start, end } = nightWindow(now)
  const times = hourly?.time || []
  const temps = hourly?.temperature_2m || []
  let min = null
  times.forEach((t, i) => {
    const temp = temps[i]
    if (temp === null || temp === undefined || t < start || t > end) return
    if (min === null || temp < min) min = temp
  })
  return min === null ? null : Math.round(min * 10) / 10
}

function readCache(key) {
  try {
    const saved = JSON.parse(localStorage.getItem(CACHE_KEY) || 'null')
    if (saved && saved.key === key && Date.now() - saved.at < CACHE_MS) return saved.data
  } catch {
    // storage blocked or corrupt: just fetch again
  }
  return null
}

function writeCache(key, data) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify({ key, at: Date.now(), data }))
  } catch {
    // storage full or blocked: fine, no cache
  }
}

/**
 * Fetch tonight's live low for farms with coordinates.
 * Returns { [farmId]: { minTempC, level } }. Throws on network errors.
 */
export async function fetchTonightLows(farms, now = new Date()) {
  const located = farms.filter((f) => Number.isFinite(f.lat) && Number.isFinite(f.lon))
  if (!located.length) return {}
  const key = located.map((f) => `${f.lat.toFixed(2)},${f.lon.toFixed(2)}`).join(';')

  let locations = readCache(key)
  if (!locations) {
    const params = new URLSearchParams({
      latitude: located.map((f) => f.lat.toFixed(4)).join(','),
      longitude: located.map((f) => f.lon.toFixed(4)).join(','),
      hourly: 'temperature_2m',
      timezone: 'Asia/Kolkata',
      past_days: '1',
      forecast_days: '2',
    })
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)
    try {
      const res = await fetch(`${URL}?${params}`, { signal: controller.signal })
      if (!res.ok) throw new Error(`Open-Meteo answered ${res.status}`)
      const body = await res.json()
      // One location comes back as an object, several as an array.
      locations = (Array.isArray(body) ? body : [body]).map((loc) => ({ hourly: loc.hourly }))
    } finally {
      clearTimeout(timer)
    }
    writeCache(key, locations)
  }

  const out = {}
  located.forEach((farm, i) => {
    const minTempC = tonightMin(locations[i]?.hourly, now)
    if (minTempC !== null) out[farm.farmId] = { minTempC, level: levelForTemp(minTempC) }
  })
  return out
}
