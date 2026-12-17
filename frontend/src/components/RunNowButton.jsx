import { useEffect, useRef, useState } from 'react'
import { getRunStatus, runNow } from '../api'

const POLL_MS = 3000
const TIMEOUT_MS = 2 * 60 * 1000

const styles = {
  wrap: { display: 'inline-flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' },
  button: {
    minHeight: 44, padding: '0 20px', borderRadius: 8, border: 'none', cursor: 'pointer',
    background: '#1565C0', color: '#fff', fontSize: '1rem', fontWeight: 600, fontFamily: 'inherit',
  },
  spinner: {
    width: 18, height: 18, borderRadius: '50%', border: '3px solid #bbb', borderTopColor: '#1565C0',
    display: 'inline-block', animation: 'himrakshak-spin 0.8s linear infinite',
  },
}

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

  return (
    <span style={styles.wrap}>
      <style>{'@keyframes himrakshak-spin { to { transform: rotate(360deg) } }'}</style>
      <button type="button" style={{ ...styles.button, opacity: phase === 'running' ? 0.6 : 1 }}
        onClick={start} disabled={phase === 'running'}>
        {farmId ? 'Run now for this farm / अभी चलाएँ' : 'Run now / अभी चलाएँ'}
      </button>
      {phase === 'running' && <span style={styles.spinner} role="status" aria-label="Running" />}
      {phase === 'done' && <span role="status" style={{ color: '#2E7D32', fontWeight: 600 }}>Done</span>}
      {phase === 'error' && <span role="alert" style={{ color: '#D32F2F' }}>{message}</span>}
    </span>
  )
}
