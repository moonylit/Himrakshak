import { getAlerts } from '../api.js'
import { narration } from '../narration.js'
import { markError, markLoading, playUrl, speak, stop, usePlayer } from '../player.js'
import Icon from './Icons.jsx'

/**
 * Big "सुनें / Listen" button for one farm's latest alert.
 * Fetches the alert only when tapped (a fresh 1-hour audio link, and no data
 * spent on farms nobody listens to). Plays the Hindi Polly MP3, or reads the
 * Hindi lines with the phone's voice when there is no MP3.
 */
export default function ListenButton({ farm }) {
  const player = usePlayer()
  const mine = player.farmId === farm.farmId
  const busy = mine && ['loading', 'playing', 'novoice'].includes(player.status)

  const onClick = async (e) => {
    e.stopPropagation()
    if (busy) {
      stop()
      return
    }
    const t = markLoading(farm.farmId)
    try {
      const [latest] = await getAlerts(farm.farmId)
      if (!latest) {
        await speak(farm.farmId, `${farm.name} जी के खेत के लिए अभी कोई चेतावनी नहीं है।`, t)
      } else if (latest.audioUrl) {
        await playUrl(farm.farmId, latest.audioUrl, t)
      } else {
        await speak(farm.farmId, narration(farm, latest), t)
      }
    } catch {
      markError(farm.farmId, t)
    }
  }

  let icon = <Icon name="play" size={16} />
  let label = 'सुनें'
  if (mine && player.status === 'loading') icon = <span className="spinner small" aria-hidden="true" />
  if (mine && player.status === 'playing') { icon = <Icon name="stop" size={16} />; label = 'रोकें' }
  if (mine && player.status === 'novoice') { icon = <Icon name="close" size={16} />; label = 'बंद करें' }
  if (mine && player.status === 'error') { icon = <Icon name="alert" size={16} />; label = 'फिर सुनें' }

  return (
    <button
      type="button"
      className={`btn listen${busy ? ' active' : ''}${mine && player.status === 'playing' ? ' playing' : ''}`}
      onClick={onClick}
      aria-label={busy ? `Stop or close the alert for ${farm.name}` : `Listen to the alert for ${farm.name} / सुनें`}
      aria-pressed={busy}
    >
      {icon}
      <span lang="hi">{label}</span>
    </button>
  )
}

/** The alert as text, shown when this phone has no Hindi voice to read it. */
export function ListenText({ farmId }) {
  const player = usePlayer()
  if (player.farmId !== farmId || player.status !== 'novoice') return null
  return (
    <p className="listen-text" role="status" lang="hi">
      इस फ़ोन में हिंदी आवाज़ नहीं है, चेतावनी यहाँ पढ़ें: {player.text}
    </p>
  )
}
