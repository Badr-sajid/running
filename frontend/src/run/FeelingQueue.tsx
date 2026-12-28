import { useState } from 'react'
import { useConnection } from '../data/connection'
import { readPendingActions } from '../data/feelings'
import { useResource } from '../data/useResource'
import AttachmentSheet from './AttachmentSheet'
import FeelingSheet from './FeelingSheet'
import ProposalSheet from '../plan/ProposalSheet'

// The automatic sheets (UX-DR9), one at a time: the Ressentis of the settled runs,
// oldest first, then each attachment to confirm, followed by the Ressenti of its run,
// then one proposal in the server's order (story 6.4), never during a typing.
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
  const proposal = pending.data?.proposals.find((p) => p.auto_open && open(`p:${p.id}`))
  if (proposal && !typing()) {
    const key = `p:${proposal.id}`
    return <ProposalSheet key={key} proposal={proposal} onDone={() => finish(key)} onLater={() => finish(key)} />
  }
  return null
}

// UX-DR8: a sheet never opens over a field being typed in.
function typing() {
  const active = document.activeElement
  return active instanceof HTMLInputElement || active instanceof HTMLTextAreaElement || active instanceof HTMLSelectElement
}
