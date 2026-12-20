import { useEffect, useRef, useState } from 'react'
import { getRunStatus, runNow } from '../api'
import Icon from './Icons.jsx'

const POLL_MS = 3000
const TIMEOUT_MS = 2 * 60 * 1000

/**
 * Starts an alert run and polls until it finishes.
 * Props: farmId (optional, run just one farm), onComplete (called after a
 * successful run so the parent can refresh farms and alerts).
 */
export default function RunNowButton({ farmId, onComplete }) {
  const [phase, setPhase] = useState('idle') // idle | running | done | error
  const [message, setMessage] = useState('')
  const timer = useRef(null)
  const alive = useRef(true)

  useEffect(() => {
    alive.current = true
    return () => { alive.current = false; clearInterval(timer.current) }
  }, [])

  const fail = (text) => {
    clearInterval(timer.current)
    if (alive.current) { setPhase('error'); setMessage(text) }
  }

  const start = async () => {
    setPhase('running')
    setMessage('')
    try {
      const { executionArn } = await runNow(farmId)
      const deadline = Date.now() + TIMEOUT_MS
      let inFlight = false
      timer.current = setInterval(async () => {
        if (inFlight) return
        if (Date.now() > deadline) return fail('This is taking too long. Check again in a minute.')
        inFlight = true
        try {
          const { status } = await getRunStatus(executionArn)
          if (!alive.current) return
          if (status === 'SUCCEEDED') {
            clearInterval(timer.current)
            setPhase('done')
            onComplete?.()
          } else if (status === 'FAILED') {
            fail('The alert run failed. Please try again.')
          }
        } catch (err) {
          fail(err.message || 'Could not check the run status')
        } finally {
          inFlight = false
        }
      }, POLL_MS)
    } catch (err) {
      fail(err.message || 'Could not start the alert run')
    }
  }

  const running = phase === 'running'
  return (
    <span className="run-now">
      <button type="button" className="btn btn-run" onClick={start} disabled={running} aria-busy={running}>
        {running ? <span className="spinner" aria-hidden="true" /> : <Icon name="refresh" size={18} />}
        <span>
          {running
            ? 'जाँच चल रही है… / Checking…'
            : farmId ? 'Run now for this farm / अभी चलाएँ' : 'Run now / अभी चलाएँ'}
        </span>
      </button>
      {running && <span className="sr-only" role="status">Running</span>}
      {phase === 'done' && (
        <span role="status" className="run-status ok"><Icon name="check" size={16} /> Done</span>
      )}
      {phase === 'error' && (
        <span role="alert" className="run-status err"><Icon name="alert" size={16} /> {message}</span>
      )}
    </span>
  )
}
