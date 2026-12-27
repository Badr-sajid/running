import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { readCache, writeCache } from './cache'
import { ConnectionContext, type Reach } from './connection'

const CONTACT = 'last-contact'

export default function ConnectionProvider({ children }: { children: ReactNode }) {
  const [reach, setReach] = useState<Reach>(() => (navigator.onLine === false ? 'offline' : 'online'))
  const [lastContact, setLastContact] = useState<Date | null>(() => readCache<true>(CONTACT)?.at ?? null)
  const [generation, setGeneration] = useState(0)

  const answered = useCallback(() => {
    const now = new Date()
    writeCache(CONTACT, true, now)
    setLastContact(now)
    setReach('online')
  }, [])
  const silent = useCallback(() => setReach(navigator.onLine === false ? 'offline' : 'server'), [])
  const refreshAll = useCallback(() => setGeneration((n) => n + 1), [])

  useEffect(() => {
    const offline = () => setReach('offline')
    // Network back: read everything again; the banner goes once the server answers.
    const online = () => setGeneration((n) => n + 1)
    // The PWA often resumes without reloading: read again when it comes back.
    const visible = () => {
      if (document.visibilityState === 'visible') setGeneration((n) => n + 1)
    }
    window.addEventListener('offline', offline)
    window.addEventListener('online', online)
    document.addEventListener('visibilitychange', visible)
    return () => {
      window.removeEventListener('offline', offline)
      window.removeEventListener('online', online)
      document.removeEventListener('visibilitychange', visible)
    }
  }, [])

  const value = useMemo(
    () => ({ reach, lastContact, generation, answered, silent, refreshAll }),
    [reach, lastContact, generation, answered, silent, refreshAll],
  )
  return <ConnectionContext.Provider value={value}>{children}</ConnectionContext.Provider>
}
