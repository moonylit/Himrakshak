import { useEffect, useState } from 'react'
import { createFarm } from '../api.js'
import { CROPS, LAT_RANGE, LON_RANGE, round4, validateFarm } from '../farmRules.js'

const OTHER = 'other'
const EMPTY = { name: '', village: '', cropChoice: CROPS[0].value, cropOther: '' }

const inRange = (value, [low, high]) => {
  const n = Number(value)
  return value !== '' && Number.isFinite(n) && n >= low && n <= high
}

/**
 * Add-farm form. Tapping the map sets latitude and longitude (draftPoint);
 * the numbers can also be typed.
 * Props: draftPoint, onDraftChange({ lat, lon } | null), onCreated(farmId)
 */
export default function FarmForm({ draftPoint, onDraftChange, onCreated }) {
  const [fields, setFields] = useState(EMPTY)
  const [lat, setLat] = useState('')
  const [lon, setLon] = useState('')
  const [errors, setErrors] = useState({})
  const [touched, setTouched] = useState(false)
  const [saving, setSaving] = useState(false)
  const [status, setStatus] = useState(null) // { kind: 'ok' | 'error', text }

  // A tap on the map fills in the coordinates.
  useEffect(() => {
    if (draftPoint) {
      setLat(String(round4(draftPoint.lat)))
      setLon(String(round4(draftPoint.lon)))
    }
  }, [draftPoint])

  const crop = fields.cropChoice === OTHER ? fields.cropOther : fields.cropChoice
  const values = { name: fields.name, village: fields.village, crop, lat, lon }

  // Re-check as the user types, once they've tried to submit.
  useEffect(() => {
    if (touched) setErrors(validateFarm(values))
  }, [touched, fields, lat, lon]) // eslint-disable-line react-hooks/exhaustive-deps

  const setField = (key) => (e) => {
    setFields((f) => ({ ...f, [key]: e.target.value }))
    setStatus(null)
  }

  const setCoord = (which) => (e) => {
    const next = { lat, lon, [which]: e.target.value }
    which === 'lat' ? setLat(e.target.value) : setLon(e.target.value)
    setStatus(null)
    if (inRange(next.lat, LAT_RANGE) && inRange(next.lon, LON_RANGE)) {
      onDraftChange?.({ lat: Number(next.lat), lon: Number(next.lon) })
    }
  }

  const submit = async (e) => {
    e.preventDefault()
    setTouched(true)
    const found = validateFarm(values)
    setErrors(found)
    if (Object.keys(found).length) return

    setSaving(true)
    setStatus(null)
    try {
      const { farmId } = await createFarm({
        name: fields.name.trim(),
        village: fields.village.trim(),
        crop: crop.trim(),
        lat: round4(lat),
        lon: round4(lon),
      })
      setStatus({ kind: 'ok', text: `खेत जुड़ गया / ${fields.name.trim()} added to the map.` })
      setFields(EMPTY)
      setLat('')
      setLon('')
      setTouched(false)
      setErrors({})
      onDraftChange?.(null)
      onCreated?.(farmId)
    } catch (err) {
      setStatus({ kind: 'error', text: err.message || 'Could not add the farm' })
    } finally {
      setSaving(false)
    }
  }

  const fieldError = (key) => errors[key] && (
    <span className="field-error" id={`farm-${key}-error`}>{errors[key]}</span>
  )
  const aria = (key) => ({
    'aria-invalid': Boolean(errors[key]),
    'aria-describedby': errors[key] ? `farm-${key}-error` : undefined,
  })

  return (
    <form className="card farm-form" onSubmit={submit} noValidate aria-labelledby="farm-form-title">
      <h2 id="farm-form-title">खेत जोड़ें / Add farm</h2>
      <p className="muted hint">
        {draftPoint ? 'जगह चुनी गई / Location picked. Tap again to move it.' : 'नक्शे पर खेत की जगह टैप करें / Tap the farm’s location on the map.'}
      </p>

      <label>
        <span>किसान या खेत का नाम / Farmer or farm name</span>
        <input value={fields.name} onChange={setField('name')} maxLength={60} autoComplete="off" {...aria('name')} />
        {fieldError('name')}
      </label>

      <label>
        <span>गाँव / Village</span>
        <input value={fields.village} onChange={setField('village')} maxLength={60} autoComplete="off" {...aria('village')} />
        {fieldError('village')}
      </label>

      <label>
        <span>फ़सल / Crop</span>
        <select value={fields.cropChoice} onChange={setField('cropChoice')}>
          {CROPS.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          <option value={OTHER}>अन्य / Other</option>
        </select>
      </label>
      {fields.cropChoice === OTHER && (
        <label>
          <span>कौन सी फ़सल? / Which crop?</span>
          <input value={fields.cropOther} onChange={setField('cropOther')} maxLength={40} {...aria('crop')} />
          {fieldError('crop')}
        </label>
      )}

      <div className="coords">
        <label>
          <span>अक्षांश / Latitude</span>
          <input inputMode="decimal" value={lat} onChange={setCoord('lat')} placeholder="30.8165" {...aria('lat')} />
          {fieldError('lat')}
        </label>
        <label>
          <span>देशांतर / Longitude</span>
          <input inputMode="decimal" value={lon} onChange={setCoord('lon')} placeholder="75.1717" {...aria('lon')} />
          {fieldError('lon')}
        </label>
      </div>

      <button type="submit" className="btn primary" disabled={saving}>
        {saving ? 'जोड़ रहे हैं… / Adding…' : 'खेत जोड़ें / Add farm'}
      </button>
      {status && (
        <p role={status.kind === 'error' ? 'alert' : 'status'} className={status.kind === 'error' ? 'form-error' : 'form-ok'}>
          {status.text}
        </p>
      )}
    </form>
  )
}
