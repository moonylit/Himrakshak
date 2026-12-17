// API layer. P2 (Ayaan) owns this file.
//
// STAND-IN: api.js did not exist on main when P1 was written, so this holds
// ONLY the P1 alert functions (getAlerts, runNow, getRunStatus). When merging,
// keep P2's file and paste these three functions in (plus the mock branches).
//
// Mock mode: when VITE_API_URL is empty the app uses fake data, so the UI works
// before the backend is deployed.

const BASE_URL = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')
const USE_MOCK = !BASE_URL

async function request(path, options) {
  const response = await fetch(`${BASE_URL}${path}`, options)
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

// ---- P1: alert engine ------------------------------------------------------

const MOCK_ALERT = {
  date: new Date().toISOString().slice(0, 10),
  minTempC: -1,
  level: 'severe',
  textHi: [
    'आज शाम खेत में हल्की सिंचाई ज़रूर करें।',
    'नर्सरी और छोटे पौधों को रात से पहले ढक दें।',
    'नियम में अनुमति हो, तो खेत की मेड़ पर सावधानी से धुआँ करें।',
  ],
  audioUrl: null,
  source: 'fallback',
}
let mockPolls = 0

/** GET /alerts?farmId=... -> latest alerts for a farm, newest first (max 7). */
export async function getAlerts(farmId) {
  if (USE_MOCK) return [MOCK_ALERT]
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
