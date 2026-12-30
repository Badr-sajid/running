import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { readJob, readSyncStatus, requestSync } from './api'
import { useConnection } from './connection'
import { SyncContext } from './sync'
import { useResource } from './useResource'

const POLL_MS = 1500
const GIVE_UP_MS = 120_000
const REOPEN_MS = 60_000
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

export default function SyncProvider({ children }: { children: ReactNode }) {
  const { reach, refreshAll } = useConnection()
  const status = useResource('sync-status', readSyncStatus)
  const [running, setRunning] = useState(false)
  const current = useRef<Promise<void> | null>(null)
  const reload = status.reload

  const run = useCallback(async () => {
    try {
      const { job_id } = await requestSync()
      setRunning(true)
      const until = Date.now() + GIVE_UP_MS
      while (Date.now() < until) {
        const job = await readJob(job_id)
        if (job.status === 'succeeded' || job.status === 'failed') break
        await wait(POLL_MS)
      }
    } catch {
      // The banner says the server is silent; the status keeps its last answer.
    } finally {
      current.current = null
      setRunning(false)
      reload()
      refreshAll()
    }
  }, [reload, refreshAll])
  // One at a time: a second call waits for the one running.
  const refresh = useCallback(() => (current.current ??= run()), [run])
  const refreshed = useCallback((ms: number) => Promise.race([refresh(), wait(ms).then(() => {})]), [refresh])

  // Opening the app looks for new Courses (FR-3, UX-DR41); a PWA often resumes
  // without reloading, so coming back to the foreground counts as opening.
  const lastOpening = useRef(0)
  const onOpening = useRef(() => {})
  useEffect(() => {
    onOpening.current = () => {
      if (reach === 'offline' || Date.now() - lastOpening.current < REOPEN_MS) return
      lastOpening.current = Date.now()
      void refresh()
    }
  })
  useEffect(() => {
    onOpening.current()
    const visible = () => {
      if (document.visibilityState === 'visible') onOpening.current()
    }
    document.addEventListener('visibilitychange', visible)
    return () => document.removeEventListener('visibilitychange', visible)
  }, [])

  const value = useMemo(
    () => ({ status, running, refresh: () => void refresh(), refreshed }),
    [status, running, refresh, refreshed],
  )
  return <SyncContext.Provider value={value}>{children}</SyncContext.Provider>
}
