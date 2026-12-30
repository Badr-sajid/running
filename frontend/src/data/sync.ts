import { createContext, useContext } from 'react'
import type { SyncStatusOut } from './api'
import type { Resource } from './useResource'

export type Sync = {
  status: Resource<SyncStatusOut>
  running: boolean
  // Looks for new Courses (FR-11): one sync at a time on the server (AR24).
  refresh: () => void
  // The same, waited for at most `ms`: true or not, the caller goes on.
  refreshed: (ms: number) => Promise<void>
}

export const SyncContext = createContext<Sync | null>(null)

export function useSync(): Sync {
  const sync = useContext(SyncContext)
  if (!sync) throw new Error('useSync outside SyncProvider')
  return sync
}
