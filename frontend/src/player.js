// One shared player, so only one alert plays at a time.
// Plays the Polly MP3 when there is one; otherwise reads the Hindi text with
// the phone's own voice (speechSynthesis), which also covers mock mode.
// When the phone has voices but none of them is Hindi, it shows the Hindi
// text instead, because an English voice reading Devanagari is gibberish.

import { useSyncExternalStore } from 'react'

let audio = null
let state = { farmId: null, status: 'idle', text: '' } // idle | loading | playing | novoice | error
let token = 0 // bumps on every stop, so a late answer for an old tap is ignored
const listeners = new Set()

function set(next) {
  state = { ...state, ...next }
  listeners.forEach((fn) => fn())
}

export const getState = () => state

export function usePlayer() {
  return useSyncExternalStore(
    (fn) => { listeners.add(fn); return () => listeners.delete(fn) },
    getState,
  )
}

export function stop() {
  token += 1
  if (audio) {
    audio.pause()
    audio.removeAttribute('src')
    audio.load()
  }
  if (typeof speechSynthesis !== 'undefined') speechSynthesis.cancel()
  set({ farmId: null, status: 'idle', text: '' })
}

/** Starts a new play for this farm and returns its token. */
export function markLoading(farmId) {
  stop()
  set({ farmId, status: 'loading' })
  return token
}

export function markError(farmId, t) {
  if (t === token) set({ farmId, status: 'error' })
}

export function playUrl(farmId, url, t) {
  if (t !== token) return Promise.resolve(true)
  if (!audio) {
    audio = new Audio()
    audio.preload = 'none'
    audio.addEventListener('ended', () => set({ farmId: null, status: 'idle' }))
    audio.addEventListener('error', () => { if (audio.getAttribute('src')) set({ status: 'error' }) })
  }
  audio.src = url
  set({ farmId, status: 'playing' })
  // Resolves true when the MP3 started, false when it could not play.
  return audio.play().then(() => true, () => {
    audio.removeAttribute('src') // so a late 'error' event doesn't undo the fallback
    return false
  })
}

export const canSpeak = () => typeof speechSynthesis !== 'undefined' && typeof SpeechSynthesisUtterance !== 'undefined'

// Chrome fills the voice list a moment after the page loads.
function loadVoices(waitMs = 1000) {
  const now = speechSynthesis.getVoices()
  if (now.length) return Promise.resolve(now)
  return new Promise((resolve) => {
    const done = () => {
      speechSynthesis.removeEventListener?.('voiceschanged', done)
      resolve(speechSynthesis.getVoices())
    }
    speechSynthesis.addEventListener?.('voiceschanged', done)
    setTimeout(done, waitMs)
  })
}

/** Split at sentence ends: Chrome can stop silently on one long utterance. */
export function sentences(text) {
  // No lookbehind (older iPhones can't parse it), and "1.5" is not a sentence end.
  return text.replace(/([।!?]|\.(?=\s))\s+/g, '$1\n').split('\n').map((s) => s.trim()).filter(Boolean)
}

export async function speak(farmId, text, t) {
  if (t !== token) return
  if (!canSpeak()) {
    set({ farmId, status: 'novoice', text })
    return
  }
  const voices = await loadVoices()
  if (t !== token) return
  const hindi = voices.find((v) => v.lang?.toLowerCase().replace('_', '-').startsWith('hi'))
  // Some Android browsers list no voices at all but still speak by language,
  // so only give up when there is a list and Hindi is not in it.
  if (!hindi && voices.length) {
    set({ farmId, status: 'novoice', text })
    return
  }
  speechSynthesis.cancel()
  const parts = sentences(text)
  set({ farmId, status: 'playing', text: '' })
  // Some browsers (and app windows) accept speak() but never start talking.
  // If nothing has started after 2.5 s, show the text instead.
  let started = false
  setTimeout(() => {
    if (started || t !== token) return
    speechSynthesis.cancel()
    set({ farmId, status: 'novoice', text })
  }, 2500)
  parts.forEach((part, i) => {
    const u = new SpeechSynthesisUtterance(part)
    u.onstart = () => { started = true }
    u.lang = 'hi-IN'
    if (hindi) u.voice = hindi
    u.rate = 0.9 // a little slower is easier to follow
    if (i === parts.length - 1) u.onend = () => { if (t === token) set({ farmId: null, status: 'idle' }) }
    u.onerror = (e) => {
      if (t !== token || e.error === 'canceled' || e.error === 'interrupted') return
      set({ status: 'novoice', text })
    }
    speechSynthesis.speak(u)
  })
}
