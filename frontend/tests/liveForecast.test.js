import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { fetchTonightLows, nightWindow, tonightMin } from '../src/liveForecast.js'

// Saved Open-Meteo answers from the alert engine's tests (min -1, 1.5 and 4°C tonight).
const fx = (n) => JSON.parse(readFileSync(new URL(`../../backend/tests/fixtures/${n}.json`, import.meta.url)))
const evening = new Date('2026-12-17T12:30:00Z') // 6 PM IST
assert.deepEqual(nightWindow(evening), { start: '2026-12-17T18:00', end: '2026-12-18T08:00' })
assert.deepEqual(nightWindow(new Date('2026-12-17T20:00:00Z')), { start: '2026-12-17T18:00', end: '2026-12-18T08:00' }) // 1:30 AM IST on the 18th
assert.deepEqual(nightWindow(new Date('2026-12-18T03:00:00Z')), { start: '2026-12-18T18:00', end: '2026-12-19T08:00' }) // 8:30 AM IST
assert.equal(tonightMin(fx('forecast_minus1').hourly, evening), -1)
assert.equal(tonightMin(fx('forecast_1_5').hourly, evening), 1.5)
assert.equal(tonightMin(fx('forecast_4').hourly, evening), 4)
assert.equal(tonightMin({ time: [], temperature_2m: [] }, evening), null)
// fetch: array answer for two farms, object for one, cache hit, failure
globalThis.localStorage = { s: {}, getItem(k) { return this.s[k] ?? null }, setItem(k, v) { this.s[k] = v } }
let calls = 0
globalThis.fetch = async (url) => { calls++; const two = url.includes('%2C'); return { ok: true, json: async () => two ? [fx('forecast_minus1'), fx('forecast_4')] : fx('forecast_1_5') } }
const farms = [{ farmId: 'a', lat: 30.8, lon: 75.1 }, { farmId: 'b', lat: 29.1, lon: 75.7 }, { farmId: 'c', lat: null, lon: null }]
assert.deepEqual(await fetchTonightLows(farms, evening), { a: { minTempC: -1, level: 'severe' }, b: { minTempC: 4, level: 'safe' } })
await fetchTonightLows(farms, evening); assert.equal(calls, 1, 'second call uses the cache')
assert.deepEqual(await fetchTonightLows([farms[0]], evening), { a: { minTempC: 1.5, level: 'risk' } })
globalThis.fetch = async () => ({ ok: false, status: 503 })
await assert.rejects(fetchTonightLows([{ farmId: 'z', lat: 10, lon: 80 }], evening))
console.log('liveForecast: all checks passed')
