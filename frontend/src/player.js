// One shared player, so only one alert plays at a time.
// Plays the Polly MP3 when there is one; otherwise reads the Hindi text with
// the phone's own voice (speechSynthesis), which also covers mock mode.

import { useSyncExternalStore } from 'react'

let audio = null
let state = { farmId: null, status: 'idle' } // idle | loading | playing | error
const listeners = new Set()

function set(next) {
  state = { ...state, ...next }
  listeners.forEach((fn) => fn())
}

export function usePlayer() {
  return useSyncExternalStore(
    (fn) => { listeners.add(fn); return () => listeners.delete(fn) },
    () => state,
  )
}

export function stop() {
  if (audio) {
    audio.pause()
    audio.removeAttribute('src')
    audio.load()
  }
  if (typeof speechSynthesis !== 'undefined') speechSynthesis.cancel()
  set({ farmId: null, status: 'idle' })
}

export function markLoading(farmId) {
  stop()
  set({ farmId, status: 'loading' })
}

export function markError(farmId) {
  set({ farmId, status: 'error' })
}

export function playUrl(farmId, url) {
  if (!audio) {
    audio = new Audio()
    audio.preload = 'none'
    audio.addEventListener('ended', () => set({ farmId: null, status: 'idle' }))
    audio.addEventListener('error', () => { if (audio.getAttribute('src')) set({ status: 'error' }) })
  }
  audio.src = url
  set({ farmId, status: 'playing' })
  return audio.play().catch(() => set({ status: 'error' }))
}

export const canSpeak = () => typeof speechSynthesis !== 'undefined' && typeof SpeechSynthesisUtterance !== 'undefined'

export function speak(farmId, text) {
  if (!canSpeak()) {
    set({ farmId, status: 'error' })
    return
  }
  speechSynthesis.cancel()
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'hi-IN'
  const hindi = speechSynthesis.getVoices().find((v) => v.lang?.toLowerCase().startsWith('hi'))
  if (hindi) utterance.voice = hindi
  utterance.rate = 0.9 // a little slower is easier to follow
  utterance.onend = () => { if (state.farmId === farmId) set({ farmId: null, status: 'idle' }) }
  utterance.onerror = () => { if (state.farmId === farmId) set({ status: 'error' }) }
  set({ farmId, status: 'playing' })
  speechSynthesis.speak(utterance)
}
