import assert from 'node:assert/strict'
import { narration } from '../src/narration.js'

const farm = { name: 'Gurpreet Singh', village: 'Moga' }
assert.equal(
  narration(farm, { level: 'severe', minTempC: -1.2, textHi: ['पहली बात।', 'दूसरी बात।'] }),
  'नमस्ते Gurpreet Singh जी। आज रात Moga में तापमान माइनस 1.2 डिग्री तक गिर सकता है। पहली बात। दूसरी बात।',
)
assert.equal(
  narration(farm, { level: 'safe', minTempC: 4, textHi: ['आज रात पाले का खतरा नहीं है।'] }),
  'नमस्ते Gurpreet Singh जी। आज रात पाले का खतरा नहीं है।',
)
// Farms added on WhatsApp can have no village name.
{
  const text = narration({ name: 'राम', village: '' }, { level: 'risk', minTempC: 1, textHi: ['ढकें।'] })
  assert.ok(text.includes('आज रात आपके इलाके में तापमान 1 डिग्री'), text)
}
console.log('narration: all checks passed')
