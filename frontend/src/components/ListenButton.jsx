import { getAlerts } from '../api.js'
import { narration } from '../narration.js'
import { markError, markLoading, playUrl, speak, stop, usePlayer } from '../player.js'

/**
 * Big "सुनें / Listen" button for one farm's latest alert.
 * Fetches the alert only when tapped (a fresh 1-hour audio link, and no data
 * spent on farms nobody listens to). Plays the Hindi Polly MP3, or reads the
 * Hindi lines with the phone's voice when there is no MP3.
 */
export default function ListenButton({ farm }) {
  const player = usePlayer()
  const mine = player.farmId === farm.farmId
  const busy = mine && (player.status === 'loading' || player.status === 'playing')

  const onClick = async (e) => {
    e.stopPropagation()
    if (busy) {
      stop()
      return
    }
    markLoading(farm.farmId)
    try {
      const [latest] = await getAlerts(farm.farmId)
      if (!latest) {
        speak(farm.farmId, `${farm.name} जी के खेत के लिए अभी कोई चेतावनी नहीं है।`)
      } else if (latest.audioUrl) {
        await playUrl(farm.farmId, latest.audioUrl)
      } else {
        speak(farm.farmId, narration(farm, latest))
      }
    } catch {
      markError(farm.farmId)
    }
  }

  let label = '▶ सुनें'
  if (mine && player.status === 'loading') label = '… सुनें'
  if (mine && player.status === 'playing') label = '■ रोकें'
  if (mine && player.status === 'error') label = '⚠ फिर सुनें'

  return (
    <button
      type="button"
      className={`btn listen${busy ? ' active' : ''}`}
      onClick={onClick}
      aria-label={busy ? `Stop the alert for ${farm.name}` : `Listen to the alert for ${farm.name} / सुनें`}
      aria-pressed={busy}
    >
      {label}
    </button>
  )
}
