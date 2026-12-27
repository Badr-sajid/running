import { useSync } from '../data/sync'

// « Synchro… » at the top while new Courses are looked for; content stays shown.
export default function SyncIndicator() {
  const { running } = useSync()
  return (
    <p role="status" className="sync-indicator">
      {running ? 'Synchro…' : ''}
    </p>
  )
}
