// Farm rules shared by the form, the map and mock mode. Matches ROADMAP sections 4 and 5.

export const CROPS = [
  { value: 'potato', label: 'आलू / Potato' },
  { value: 'mustard', label: 'सरसों / Mustard' },
  { value: 'wheat', label: 'गेहूँ / Wheat' },
  { value: 'peas', label: 'मटर / Peas' },
  { value: 'chickpea', label: 'चना / Chickpea' },
  { value: 'vegetables', label: 'सब्ज़ियाँ / Vegetables' },
]

export const LAT_RANGE = [6, 37]
export const LON_RANGE = [68, 98]

// Pin colours by lastLevel (section 4). No data yet is grey.
export const LEVEL_COLOURS = { severe: '#D32F2F', risk: '#F9A825', safe: '#2E7D32' }
export const NO_DATA_COLOUR = '#9E9E9E'
export const LEVEL_LABELS = {
  severe: 'भारी पाला / Severe frost',
  risk: 'पाले का खतरा / Frost risk',
  safe: 'सुरक्षित / Safe',
}
const LEVEL_ORDER = { severe: 0, risk: 1, safe: 2 }

/** Section 4 thresholds, the same as the alert engine's forecast step. */
export function levelForTemp(minTempC) {
  if (minTempC <= 0) return 'severe'
  if (minTempC <= 2) return 'risk'
  return 'safe'
}

export const levelColour = (level) => LEVEL_COLOURS[level] || NO_DATA_COLOUR
export const levelLabel = (level) => LEVEL_LABELS[level] || 'अभी जाँच नहीं / Not checked yet'

/** Severe first, then risk, safe and not checked; ties by name. */
export function sortByLevel(farms) {
  const rank = (f) => LEVEL_ORDER[f.lastLevel] ?? 3
  return [...farms].sort((a, b) => rank(a) - rank(b) || (a.name || '').localeCompare(b.name || ''))
}

/** Same checks as the API. Returns { field: message } for each problem (empty when valid). */
export function validateFarm({ name, village, crop, lat, lon }) {
  const errors = {}
  const text = (value, field, max) => {
    const v = (value ?? '').toString().trim()
    if (!v) errors[field] = 'ज़रूरी है / Required'
    else if (v.length > max) errors[field] = `${max} अक्षर तक / Up to ${max} characters`
  }
  text(name, 'name', 60)
  text(village, 'village', 60)
  text(crop, 'crop', 40)
  const coord = (value, field, [low, high]) => {
    if (value === '' || value === null || value === undefined) {
      errors[field] = 'नक्शे पर टैप करें / Tap the map'
      return
    }
    const n = Number(value)
    if (!Number.isFinite(n) || n < low || n > high) errors[field] = `${low} से ${high} / Between ${low} and ${high}`
  }
  coord(lat, 'lat', LAT_RANGE)
  coord(lon, 'lon', LON_RANGE)
  return errors
}

export const round4 = (n) => Math.round(Number(n) * 10000) / 10000
