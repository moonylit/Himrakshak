// API layer. P2 (Ayaan) owns this file; P1 (Rohan) adds alert functions in the P1 section.
// Contract: ROADMAP section 5. Components call only these functions.
//
// Mock mode: when VITE_API_URL is empty the app uses src/mock.json, so the UI
// works before the backend is deployed.

import mock from './mock.json'
import { validateFarm, round4 } from './farmRules.js'

const BASE_URL = (import.meta.env.VITE_API_URL || '').trim().replace(/\/$/, '')
export const USE_MOCK = !BASE_URL

async function request(path, options) {
  let response
  try {
    response = await fetch(`${BASE_URL}${path}`, options)
  } catch {
    throw new Error('Network error. Check your connection and try again.')
  }
  let body = null
  try {
    body = await response.json()
  } catch {
    // non-JSON error body
  }
  if (!response.ok) {
    throw new Error((body && body.error) || `Request failed (${response.status})`)
  }
  return body
}

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const clone = (value) => JSON.parse(JSON.stringify(value))

// ---- P2: farms ---------------------------------------------------------------

const mockFarms = clone(mock.farms)

/** GET /farms -> [{ farmId, name, village, crop, lat, lon, lastLevel, lastMinTempC, lastAlertDate }] sorted by name. */
export async function getFarms() {
  if (USE_MOCK) {
    await delay(300)
    return clone(mockFarms).sort((a, b) => a.name.localeCompare(b.name))
  }
  return request('/farms')
}

/** POST /farms { name, village, crop, lat, lon } -> { farmId }. Throws with the API's error message on 400. */
export async function createFarm(farm) {
  if (USE_MOCK) {
    await delay(300)
    const problems = Object.values(validateFarm(farm))
    if (problems.length) throw new Error(problems[0])
    const farmId = `mock-${crypto.randomUUID()}`
    mockFarms.push({
      farmId,
      name: farm.name.trim(),
      village: farm.village.trim(),
      crop: farm.crop.trim().toLowerCase(),
      lat: round4(farm.lat),
      lon: round4(farm.lon),
      lastLevel: null,
      lastMinTempC: null,
      lastAlertDate: null,
    })
    return { farmId }
  }
  return request('/farms', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(farm),
  })
}

// ---- P1: alert engine ----------------------------------------------------------
// Same signatures as P1's functions on p1-alert-engine; mock data comes from mock.json.

let mockPolls = 0

// Real Polly voice notes (Kajal, neural) for the demo farms, made once from
// the same text the alert engine speaks (backend/src/alerts/voice.py), so mock
// mode plays the real voice instead of the phone's own.
const demoAudio = Object.fromEntries(
  Object.entries(import.meta.glob('./demo-audio/*.mp3', { eager: true, query: '?url', import: 'default' }))
    .map(([path, url]) => [path.split('/').pop().replace(/\.mp3$/, ''), url]),
)

/** GET /alerts?farmId=... -> latest alerts for a farm, newest first (max 7). */
export async function getAlerts(farmId) {
  if (USE_MOCK) {
    await delay(200)
    return clone(mock.alerts[farmId] || []).map((alert, i) => (
      i === 0 && demoAudio[farmId] ? { ...alert, audioUrl: demoAudio[farmId] } : alert
    ))
  }
  return request(`/alerts?farmId=${encodeURIComponent(farmId)}`)
}

/** POST /run -> { executionArn, startedAt }. Pass a farmId to run one farm. */
export async function runNow(farmId) {
  if (USE_MOCK) {
    mockPolls = 0
    return { executionArn: 'mock-execution', startedAt: new Date().toISOString() }
  }
  return request('/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(farmId ? { farmId } : {}),
  })
}

/** GET /run/status?executionArn=... -> { status: RUNNING | SUCCEEDED | FAILED }. */
export async function getRunStatus(executionArn) {
  if (USE_MOCK) {
    mockPolls += 1
    return { status: mockPolls < 2 ? 'RUNNING' : 'SUCCEEDED' }
  }
  return request(`/run/status?executionArn=${encodeURIComponent(executionArn)}`)
}
