// The same words the Polly voice note says (backend/src/alerts/voice.py), used
// when the phone reads an alert aloud because there is no MP3 (mock mode, or a
// safe night, which gets no voice note).
export function narration(farm, alert) {
  const hello = `नमस्ते ${farm.name} जी।`
  if (alert.level === 'safe') return [hello, ...alert.textHi].join(' ')
  const temp = String(alert.minTempC).replace('-', 'माइनस ')
  const place = (farm.village || '').trim() || 'आपके इलाके' // farms added on WhatsApp may have no village
  return [hello, `आज रात ${place} में तापमान ${temp} डिग्री तक गिर सकता है।`, ...alert.textHi].join(' ')
}
