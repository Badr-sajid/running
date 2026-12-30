// The last answer of each read, kept on the iPhone for offline reading (UX-DR43).
// Reads only: nothing is ever queued for sending.
const PREFIX = 'running:cache:'

export type Cached<T> = { data: T; at: Date }

// An answer kept by another build is not read: its shape may be older than the
// screens that read it (a missing field once left Profil coureur unreadable).
const BUILD = __BUILD_ID__

export function readCache<T>(key: string): Cached<T> | null {
  try {
    const raw = localStorage.getItem(PREFIX + key)
    if (!raw) return null
    const { data, at, build } = JSON.parse(raw) as { data: T; at: string; build?: string }
    if (build !== BUILD) return null
    return { data, at: new Date(at) }
  } catch {
    return null
  }
}

export function writeCache<T>(key: string, data: T, at = new Date()): void {
  try {
    localStorage.setItem(PREFIX + key, JSON.stringify({ data, at: at.toISOString(), build: BUILD }))
  } catch {
    // A full or disabled storage only loses the offline copy.
  }
}
