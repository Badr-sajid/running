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

    void check()

    return () => {
      active = false
    }
  }, [])

  return <p role="status">{MESSAGES[status]}</p>
}