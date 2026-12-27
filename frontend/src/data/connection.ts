import { createContext, useContext } from 'react'

// online: the server answered last; offline: no network; server: network, but the
// server is silent (Tailscale off, VPS down) — UX-DR43.
export type Reach = 'online' | 'offline' | 'server'

export type Connection = {
  reach: Reach
  // The last time the server answered: the date of what the screens show.
  lastContact: Date | null
  // Changes when everything should be read again (network back, app reopened).
  generation: number
  answered: () => void
  silent: () => void
  refreshAll: () => void
}

export const ConnectionContext = createContext<Connection>({
  reach: 'online',
  lastContact: null,
  generation: 0,
  answered: () => {},
  silent: () => {},
  refreshAll: () => {},
})

export const useConnection = () => useContext(ConnectionContext)

// Why an action is not possible right now, or undefined when it is.
export function offlineReason(reach: Reach): string | undefined {
  if (reach === 'offline') return 'Hors ligne : disponible une fois reconnecté.'
  if (reach === 'server') return 'Serveur injoignable : disponible une fois reconnecté.'
  return undefined
}
