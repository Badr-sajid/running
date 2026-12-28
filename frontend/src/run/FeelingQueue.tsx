import { useState } from 'react'
import { useConnection } from '../data/connection'
import { readPendingActions } from '../data/feelings'
import { useResource } from '../data/useResource'
import AttachmentSheet from './AttachmentSheet'
import FeelingSheet from './FeelingSheet'

// The automatic sheets (UX-DR9), one at a time: the Ressentis of the settled runs,
// oldest first, then each attachment to confirm, followed by the Ressenti of its run.
// The list is read again when the app reopens, after a sync and when the network
// comes back.
export default function FeelingQueue() {
  const { generation } = useConnection()
  const pending = useResource('pending-actions', readPendingActions)
  const [done, setDone] = useState<string[]>([])
  // « Plus tard » lasts until the network comes back (a new generation).
  const [deferred, setDeferred] = useState({ generation, ids: [] as string[] })
  const later = deferred.generation === generation ? deferred.ids : []
  const open = (key: string) => !done.includes(key) && !later.includes(key)
  const finish = (key: string) => {
    setDone((keys) => [...keys, key])
    pending.reload()
  }
  const postpone = (key: string) => setDeferred({ generation, ids: [...later, key] })

  const feeling = pending.data?.feelings.find((f) => open(`f:${f.icu_activity_id}`))
  if (feeling) {
    const key = `f:${feeling.icu_activity_id}`
    return <FeelingSheet key={key} run={feeling} onSent={() => finish(key)} onLater={() => postpone(key)} />
  }
  const question = pending.data?.attachments.find((a) => open(`a:${a.icu_activity_id}`))
  if (question) {
    const key = `a:${question.icu_activity_id}`
    return (
      <AttachmentSheet key={key} question={question} onAnswered={() => finish(key)} onLater={() => postpone(key)} />
    )
  }
  return null
}
