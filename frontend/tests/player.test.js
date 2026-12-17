import assert from 'node:assert/strict'
import { getState, markLoading, sentences, speak, stop } from '../src/player.js'

// Decimals stay whole; Hindi and English sentence ends split.
assert.deepEqual(
  sentences('नमस्ते राम जी। तापमान माइनस 1.5 डिग्री तक गिर सकता है। Cover the crop. ठीक है?'),
  ['नमस्ते राम जी।', 'तापमान माइनस 1.5 डिग्री तक गिर सकता है।', 'Cover the crop.', 'ठीक है?'],
)

// A tap that was stopped before its alert arrived must not start anything.
const t1 = markLoading('farm-a')
stop()
await speak('farm-a', 'नमस्ते।', t1)
assert.deepEqual(getState(), { farmId: null, status: 'idle', text: '' })

// A newer tap wins over an older one that answers late.
const old = markLoading('farm-a')
const fresh = markLoading('farm-b')
await speak('farm-b', 'नई।', fresh)
await speak('farm-a', 'पुरानी।', old)
// Node has no speechSynthesis, so the newest tap shows its text instead.
assert.deepEqual(getState(), { farmId: 'farm-b', status: 'novoice', text: 'नई।' })

console.log('player: all checks passed')
