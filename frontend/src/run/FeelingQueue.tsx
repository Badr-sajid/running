import { useState } from 'react'
import { useConnection } from '../data/connection'
import { readPendingActions } from '../data/feelings'
import { useResource } from '../data/useResource'
import FeelingSheet from './FeelingSheet'

// The automatic sheets (UX-DR9): one Ressenti per run, oldest first. The list is read
// again when the app reopens, after a sync and when the network comes back.
export default function FeelingQueue() {
  const { generation } = useConnection()
  const pending = useResource('pending-actions', readPendingActions)
  const [sent, setSent] = useState<string[]>([])
  // « Plus tard » lasts until the network comes back (a new generation): the sheet
  // returns then.
  const [deferred, setDeferred] = useState({ generation, ids: [] as string[] })
  const later = deferred.generation === generation ? deferred.ids : []

  const next = pending.data?.feelings.find(
    (f) => !sent.includes(f.icu_activity_id) && !later.includes(f.icu_activity_id),
  )
  if (!next) return null
  return (
    <FeelingSheet
      key={next.icu_activity_id}
      run={next}
      onSent={() => {
        setSent((ids) => [...ids, next.icu_activity_id])
        pending.reload()
      }}
      onLater={() => setDeferred({ generation, ids: [...later, next.icu_activity_id] })}
    />
  )
}
