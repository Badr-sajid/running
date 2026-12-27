import { useCallback, useEffect, useRef, useState } from 'react'
import { readCache, writeCache } from './cache'
import { useConnection } from './connection'
import { ApiError } from './http'

export type Resource<T> = {
  data: T | null
  savedAt: Date | null // when `data` came from the server
  loading: boolean
  failed: boolean // the last read did not get an answer: `data` may be older
  reload: () => void
  replace: (data: T) => void // after an action answered with the new state
}

// A read of the API, kept for offline reading, read again when the network comes back
// or the app reopens (UX-DR43).
export function useResource<T>(key: string, load: () => Promise<T>): Resource<T> {
  const { generation, answered, silent } = useConnection()
  const loader = useRef(load)
  useEffect(() => {
    loader.current = load
  })
  const [tick, setTick] = useState(0)
  const [state, setState] = useState(() => {
    const cached = readCache<T>(key)
    return { data: cached?.data ?? null, savedAt: cached?.at ?? null, loading: true, failed: false }
  })

  useEffect(() => {
    let active = true
    loader.current().then(
      (data) => {
        if (!active) return
        const at = new Date()
        writeCache(key, data, at)
        answered()
        setState({ data, savedAt: at, loading: false, failed: false })
      },
      (error: unknown) => {
        if (!active) return
        if (error instanceof ApiError && error.network) silent()
        else answered() // the server answered, with an error
        setState((before) => ({ ...before, loading: false, failed: true }))
      },
    )
    return () => {
      active = false
    }
  }, [key, generation, tick, answered, silent])

  const reload = useCallback(() => setTick((n) => n + 1), [])
  const replace = useCallback(
    (data: T) => {
      const at = new Date()
      writeCache(key, data, at)
      setState({ data, savedAt: at, loading: false, failed: false })
    },
    [key],
  )
  return { ...state, reload, replace }
}
