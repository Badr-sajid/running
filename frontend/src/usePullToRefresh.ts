import { useEffect, useRef } from 'react'

const PULL_PX = 80

// Pull down from the top of the screen to look for new Courses (UX: Interaction
// Primitives). Always doubled by a « Rafraîchir » button or reopening the app.
export function usePullToRefresh(onPull: () => void) {
  const callback = useRef(onPull)
  useEffect(() => {
    callback.current = onPull
  })
  useEffect(() => {
    let startY: number | null = null
    const start = (event: TouchEvent) => {
      startY = window.scrollY <= 0 ? event.touches[0].clientY : null
    }
    const end = (event: TouchEvent) => {
      if (startY !== null && event.changedTouches[0].clientY - startY > PULL_PX) callback.current()
      startY = null
    }
    window.addEventListener('touchstart', start, { passive: true })
    window.addEventListener('touchend', end, { passive: true })
    return () => {
      window.removeEventListener('touchstart', start)
      window.removeEventListener('touchend', end)
    }
  }, [])
}
