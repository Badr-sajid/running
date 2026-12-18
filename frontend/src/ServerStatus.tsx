import { useEffect, useState } from 'react'
import { getHealth } from './api'

type Status = 'checking' | 'reachable' | 'unreachable'

const MESSAGES: Record<Status, string> = {
  checking: 'Vérification du serveur…',
  reachable: 'Serveur joignable',
  unreachable: 'Serveur injoignable — vérifie Tailscale',
}

export default function ServerStatus() {
  const [status, setStatus] = useState<Status>('checking')

  useEffect(() => {
    let active = true

    async function check() {
      try {
        const { data } = await getHealth({ signal: AbortSignal.timeout(5000) })
        if (active) setStatus(data?.status === 'ok' ? 'reachable' : 'unreachable')
      } catch {
        if (active) setStatus('unreachable')
      }
    }

    // An app opened from the iPhone home screen often resumes without reloading,
    // so the server is checked again each time it comes back to the foreground.
    function checkWhenVisible() {
      if (document.visibilityState === 'visible') void check()
    }

    void check()
    document.addEventListener('visibilitychange', checkWhenVisible)

    return () => {
      active = false
      document.removeEventListener('visibilitychange', checkWhenVisible)
    }
  }, [])

  return <p role="status">{MESSAGES[status]}</p>
}